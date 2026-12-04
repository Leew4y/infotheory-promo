"""Text-to-speech adapter for narration (scripts/narrate.ts runs it; one process per run, the model loaded once).

    python audio/tts.py <job.json>

job.json: { "backend": "fake" | "cosyvoice3" | "cosyvoice3-mlx", "model_dir": ..., "src_dir": ... (cosyvoice3),
            "voice": { "wav": <prompt wav>, "text": <its transcript>, "language": <e.g. chinese>,
                       "mode"?: "zero_shot" | "cross_lingual" (cross_lingual: cosyvoice3 only),
                       "fade"?: <seconds of raised-cosine fade at both trimmed edges> },
            "lines": [ { "id", "read", "seed", "out" } ] }

Each line's reading is synthesized and written to `out` as a 16-bit mono WAV at the backend's sample rate, with the
silence before and after the speech trimmed (speech: a run of at least 50 ms of 10 ms frames whose RMS is above both
-45 dBFS and the line's loudest frame - 30 dB, so neither an isolated click nor a second of breath noise before the
first word counts; 30 ms kept on each side), so a line's placement in the film is where its speech starts. One JSON object per line goes to stdout:
{ "id", "out", "rate", "samples" }. Everything else (model logs) goes to stderr.

Backends:
  fake        standard library only, any Python: a deterministic speech-like noise burst of 0.2 s per character of
              the reading (whitespace excluded) at 24 kHz, -18 dBFS RMS, seeded by the line's seed. For tests.
  cosyvoice3  Fun-CosyVoice3-0.5B (zero-shot from the voice prompt), imported only here; needs the TTS environment
              (just tts-setup). Seeded per line (set_all_random_seed); the yielded segments of one line are joined.
              No text normaliser: CosyVoice would otherwise use ttsfrd or wetext, whose resources wetext downloads at
              run time without a pinned revision (and silently falls back to none when that fails). Both are blocked,
              so only the pinned CosyVoice code shapes the text; numbers, versions and amounts are written out in each
              line's reading (narration.json "read").
  cosyvoice3-mlx  the same model (Fun-CosyVoice3-0.5B, converted to MLX: aufklarer/CosyVoice3-0.5B-MLX-bf16) on Apple
              silicon, through the `speech` command-line tool (Homebrew formula speech, soniqo/speech-swift); one
              process per line. Full zero-shot conditioning (prompt tokens and features from the speech tokenizer, as
              upstream), seeded per line: the same seed gives the same samples on the same machine. Made by
              just tts-setup on macOS (the pinned bundle in model_dir). Needs only the standard library here.

The top level imports only the standard library, so the fake and cosyvoice3-mlx backends run under any Python.
"""
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import wave

ADAPTER_VERSION = 3
FAKE_RATE = 24000
FAKE_SECONDS_PER_CHAR = 0.2
TRIM_DB = -45.0
TRIM_REL = -30.0  # dB below the line's loudest frame
TRIM_KEEP = 0.03
TRIM_RUN = 5  # frames: speech starts and ends with a run of this many loud frames


def trim(samples, rate):
    """Indices [a, b) of the speech in a float sample list: from the first to the last run of TRIM_RUN 10 ms frames
    with RMS above TRIM_DB and above the loudest frame + TRIM_REL (any such frame when no run is that long), with
    TRIM_KEEP around."""
    if not samples:
        raise SystemExit('tts: a line came out silent')
    n = max(1, rate // 100)
    rms = [math.sqrt(sum(x * x for x in samples[i:i + n]) / len(samples[i:i + n])) for i in range(0, len(samples), n)]
    floor = max(10 ** (TRIM_DB / 20), max(rms) * 10 ** (TRIM_REL / 20))
    flags = [r > floor for r in rms]
    if not any(flags):
        raise SystemExit('tts: a line came out silent')
    runs = [k for k in range(len(flags) - TRIM_RUN + 1) if all(flags[k:k + TRIM_RUN])]
    first, last = (runs[0], runs[-1] + TRIM_RUN - 1) if runs else (flags.index(True), len(flags) - 1 - flags[::-1].index(True))
    keep = int(TRIM_KEEP * rate)
    return max(0, first * n - keep), min(len(samples), last * n + n + keep)


def write_wav(path, samples, rate):
    """16-bit mono WAV, written to a temporary name and renamed into place."""
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = f'{path}.{os.getpid()}.tmp'
    pcm = b''.join(struct.pack('<h', max(-32767, min(32767, int(round(x * 32767))))) for x in samples)
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    os.replace(tmp, path)


def fake_backend(job):
    def synth(read, seed):
        rng = random.Random(seed)
        chars = sum(1 for c in read if not c.isspace())
        n = round(FAKE_SECONDS_PER_CHAR * chars * FAKE_RATE)
        out, lp = [], 0.0
        for i in range(n):
            t = i / FAKE_RATE
            lp += 0.35 * (rng.uniform(-1, 1) - lp)  # band-limited noise
            env = 0.75 + 0.25 * math.cos(2 * math.pi * 4 * t)  # syllable-rate swell, never silent
            edge = min(1.0, i / (0.005 * FAKE_RATE), (n - 1 - i) / (0.005 * FAKE_RATE) + 1e-9)
            out.append(lp * env * edge)
        rms = math.sqrt(sum(x * x for x in out) / max(1, len(out))) or 1.0
        g = 10 ** (-18 / 20) / rms
        return [x * g for x in out], FAKE_RATE
    return synth


def cosyvoice3_backend(job):
    src = job['src_dir']
    sys.path[:0] = [src, os.path.join(src, 'third_party', 'Matcha-TTS')]
    # block the text normalisers (see the docstring): an import of either fails, and CosyVoice runs without one
    sys.modules['ttsfrd'] = None
    sys.modules['wetext'] = None
    import torch  # noqa: E402  (the TTS environment)
    from cosyvoice.cli.cosyvoice import AutoModel
    from cosyvoice.utils.common import set_all_random_seed
    # GPU memory on a 6 GB laptop GPU (beside the desktop): every checkpoint is read into CPU memory and copied into
    # the parameters (CosyVoice maps them straight to the GPU, holding a second copy while loading, which ran out of
    # memory). fp32: fp16 also fits but was ~4x slower here (RTF 5-9 against 1.2-2.0, RTX 3060 Laptop, 2026-10-10).
    load = torch.load
    def cpu_load(*a, **k):
        # memory-mapped where the checkpoint allows it: the weights are paged in from disk while they are copied to the
        # GPU instead of being held twice in RAM (the model failed to load with ~2.5 GB of RAM free; same weights)
        try:
            return load(*a, **{**k, 'map_location': 'cpu', 'mmap': True})
        except (RuntimeError, ValueError):
            return load(*a, **{**k, 'map_location': 'cpu'})
    torch.load = cpu_load
    try:
        model = AutoModel(model_dir=job['model_dir'], fp16=False)
    finally:
        torch.load = load
    if model.frontend.text_frontend != '':
        raise SystemExit(f'tts: expected no text normaliser, CosyVoice loaded {model.frontend.text_frontend!r}')
    prompt = 'You are a helpful assistant.<|endofprompt|>' + job['voice']['text']
    cross = job['voice'].get('mode') == 'cross_lingual'

    def synth(read, seed):
        set_all_random_seed(seed)
        if cross:  # the prompt's language differs from the reading's: timbre from the prompt, no transcript
            gen = model.inference_cross_lingual('You are a helpful assistant.<|endofprompt|>' + read, job['voice']['wav'], stream=False)
        else:
            gen = model.inference_zero_shot(read, prompt, job['voice']['wav'], stream=False)
        parts = [o['tts_speech'] for o in gen]
        if not parts:
            raise SystemExit(f'tts: cosyvoice3 produced nothing for "{read}"')
        audio = torch.cat(parts, dim=1)[0].float().cpu().numpy()
        return audio.tolist(), int(model.sample_rate)
    return synth


def read_wav(path):
    """Float samples and rate of a 16-bit mono PCM WAV."""
    with wave.open(path, 'rb') as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise SystemExit(f'tts: {path} is not 16-bit mono PCM')
        rate, raw = w.getframerate(), w.readframes(w.getnframes())
    return [s / 32768 for s in struct.unpack(f'<{len(raw) // 2}h', raw)], rate


def cosyvoice3_mlx_backend(job):
    exe = shutil.which('speech')
    if not exe:
        raise SystemExit('tts: the speech command is not on PATH (macOS: just tts-setup, or brew install speech)')
    bundle = job['model_dir']
    tokenizer = os.path.join(bundle, 'speech_tokenizer.safetensors')
    if not os.path.isfile(tokenizer):
        raise SystemExit(f'tts: {tokenizer} missing: run just tts-setup')
    voice = job['voice']
    if voice.get('mode') == 'cross_lingual':
        # the speech tool is driven with the prompt's transcript (full zero-shot cloning, checked below); a cross-lingual
        # call is not implemented for it here, so refuse rather than synthesize zero-shot under a cross_lingual key
        raise SystemExit('tts: voice mode "cross_lingual" is implemented for the cosyvoice3 backend only, not cosyvoice3-mlx')

    def synth(read, seed):
        out = f"{job['lines_dir']}/{seed}.speech.wav"
        cmd = [exe, 'speak', '--engine', 'cosyvoice', '--language', voice.get('language', 'chinese'),
               '--cosy-bundle-dir', bundle, '--cosy-speech-tokenizer', tokenizer,
               '--voice-sample', voice['wav'], '--cosy-reference-transcript', voice['text'],
               '--seed', str(seed), '-o', out, '--', read]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log = p.stdout or ''
        # without the tokenizer the tool falls back to speaker-embedding-only cloning (lower fidelity): refuse that.
        # The check reads the tool's log line (verified with speech 0.0.28); if a newer version words it otherwise,
        # this fails loudly rather than accepting a lower-fidelity clone.
        if p.returncode != 0:
            sys.stderr.write(log)
            raise SystemExit(f'tts: speech failed for "{read}" (exit {p.returncode})')
        if 'prompt_token + prompt_feat' not in log:
            sys.stderr.write(log)
            raise SystemExit('tts: speech did not report full zero-shot cloning ("prompt_token + prompt_feat"): the speech '
                             'tool may have changed its output (verified with 0.0.28; brew list --versions speech)')
        samples, rate = read_wav(out)
        os.remove(out)
        return samples, rate
    return synth


BACKENDS = {'fake': fake_backend, 'cosyvoice3': cosyvoice3_backend, 'cosyvoice3-mlx': cosyvoice3_mlx_backend}


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: python audio/tts.py <job.json>')
    with open(sys.argv[1], encoding='utf-8') as f:
        job = json.load(f)
    if job.get('backend') not in BACKENDS:
        raise SystemExit(f"tts: unknown backend {job.get('backend')!r} (one of {', '.join(BACKENDS)})")
    job.setdefault('lines_dir', os.path.dirname(os.path.abspath(sys.argv[1])))
    synth = BACKENDS[job['backend']](job)
    fade = float(job.get('voice', {}).get('fade') or 0)
    for line in job['lines']:
        samples, rate = synth(line['read'], int(line['seed']))
        a, b = trim(samples, rate)
        out = samples[a:b]
        if fade > 0:  # raised-cosine edges, so a cut inside a breath or a vowel does not click
            k = min(len(out) // 2, int(fade * rate))
            for i in range(k):
                g = 0.5 - 0.5 * math.cos(math.pi * i / k)
                out[i] *= g
                out[-1 - i] *= g
        write_wav(line['out'], out, rate)
        print(json.dumps({'id': line['id'], 'out': line['out'], 'rate': rate, 'samples': b - a}), flush=True)


if __name__ == '__main__':
    main()
