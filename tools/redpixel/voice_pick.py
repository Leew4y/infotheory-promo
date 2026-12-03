"""Pick one take per line of redpixel's narration and join them into an audition file, at the engine's own pace.

    ~/envs/research/bin/python tools/redpixel/voice_pick.py <takes dir>

Same rule as grow1's voice_pick.py --natural (tools/grow1/voice_pick.py): among the takes whose transcript matches the
line, those within 15 % of the median speaking rate, the one most like voice H (WeSpeaker cosine against the mean of
grow1's committed voice-H lines). Takes are kept as the engine made them (no pause shortening, never sped up) and
joined with ordinary gaps (0.45 s; 0.6 s after the question and after 「又红了」). Writes audition.wav / .mp3,
picked.json and bounds.json (each line's start and end in the audition) in the takes dir.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1'))
import voice_pick as GP  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('redpixel_voice_takes', os.path.join(HERE, 'voice_takes.py'))
_rv = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_rv)
LINES = _rv.LINES                                    # this film's lines (grow1's voice_takes has the same module name)

ORDER = list(LINES)
GAP = {'r1': 0.6, 'r6': 0.6}


def main():
    d = os.path.abspath(sys.argv[1])
    cache = os.path.join(d, 'ref16k'); os.makedirs(cache, exist_ok=True)
    refs = [GP.emb(GP.as16k(os.path.join(GP.REPO, 'films', 'grow1', 'narration', f'{i}.flac'), os.path.join(cache, f'{i}.wav')))
            for i in GP.ORDER]
    mean = np.mean(refs, axis=0); mean /= np.linalg.norm(mean)
    takes = [json.loads(l) for l in open(os.path.join(d, 'takes.jsonl'), encoding='utf-8')]
    for t in takes:
        t['sim'] = float(GP.emb(GP.as16k(t['file'], os.path.join(cache, os.path.basename(t['file'])))) @ mean)
        x, r = GP.read(t['file'])
        t['x'], t['sr'] = x, r
        n = len([ch for ch in t['asr'] if ch not in GP.PUNCT])
        t['rate'] = n / (len(x) / r) if len(x) else 0
    med = float(np.median([t['rate'] for t in takes if t['match']]))
    print(f'{sum(t["match"] for t in takes)}/{len(takes)} takes read right; median rate {med:.2f} syl/s')
    parts, picked, bounds, pos, sr = [], {}, {}, 0.0, None
    for i in ORDER:
        ok = [t for t in takes if t['id'] == i and t['match']]
        near = [t for t in ok if abs(t['rate'] - med) <= 0.15 * med] or ok
        if not near:
            sys.exit(f'no take of {i} reads right')
        b = max(near, key=lambda t: t['sim'])
        sr = b['sr']
        picked[i] = {k: b[k] for k in ('seed', 'file', 'seconds', 'asr', 'sim', 'rate')}
        dur = len(b['x']) / sr
        bounds[i] = (round(pos, 3), round(pos + dur, 3))
        g = GAP.get(i, 0.45)
        parts += [b['x'], np.zeros(int(sr * g), np.int16)]
        pos += dur + g
        print(f'  {i}  take {b["seed"]}  {dur:5.2f} s  {b["rate"]:.2f} syl/s  sim {b["sim"]:.3f}  {b["asr"]}')
    y = np.concatenate(parts[:-1])
    out = os.path.join(d, 'audition.wav')
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-af', 'loudnorm=I=-16:TP=-1.5', '-ar', '44100', '-b:a', '192k',
                    out[:-4] + '.mp3'], check=True)
    json.dump(picked, open(os.path.join(d, 'picked.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(bounds, open(os.path.join(d, 'bounds.json'), 'w'), indent=1)
    print(f'{len(y) / sr:.2f} s -> {out[:-4]}.mp3')


if __name__ == '__main__':
    main()
