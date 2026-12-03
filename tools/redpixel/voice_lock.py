"""Commit redpixel's approved narration (the user, 2026-12-02: 「配音可以」 to out/redpixel/voice/audition.mp3).

    ~/envs/research/bin/python tools/redpixel/voice_lock.py [picked json, default out/redpixel/voice/picked.json]

Writes films/redpixel/narration/<id>.flac (each picked take as the engine made it, trimmed by voice_takes.py) and
films/redpixel/narration.lock.json: per line the text, duration (s), sha256 of the FLAC, spans (speech between pauses,
the rule of scripts/narrate.ts and tools/grow1/pixel/voice_lock.py: 10 ms frames of 16 kHz mono louder than both
-45 dBFS and the loudest frame - 30 dB, pauses of at least 0.15 s, spans under 50 ms dropped) and the take. A take
cannot be made again identically, so these files are the narration; audio/mix.py checks them by sha256. Where each
line plays is timeline.py's job, not the lock's.
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
_spec = importlib.util.spec_from_file_location('redpixel_voice_takes', os.path.join(HERE, 'voice_takes.py'))
_rv = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_rv)
LINES, bare = _rv.LINES, _rv.G.bare
OUT = os.path.join(REPO, 'films', 'redpixel')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def spans(path):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                       capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.int16).astype(np.float64) / 32768
    n = 160
    rms = [float(np.sqrt(np.mean(x[i:i + n] ** 2))) for i in range(0, len(x), n)]
    floor = max(10 ** (-45 / 20), max(rms) * 10 ** (-30 / 20))
    runs = []
    for k, r in enumerate(rms):
        if r <= floor:
            continue
        if runs and k - runs[-1][1] <= 15:
            runs[-1][1] = k + 1
        else:
            runs.append([k, k + 1])
    return [[a / 100, b / 100] for a, b in runs if b - a >= 5]


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'out', 'redpixel', 'voice', 'picked.json')
    picked = json.load(open(src, encoding='utf-8'))
    if list(picked) != list(LINES):
        sys.exit(f'the picked lines are not the script: {list(picked)}')
    for i, v in picked.items():
        if bare(v['asr']) != bare(LINES[i]):
            sys.exit(f'{i}: the transcript {v["asr"]} is not the line {LINES[i]}')
    os.makedirs(os.path.join(OUT, 'narration'), exist_ok=True)
    lock = {}
    for i, v in picked.items():
        flac = os.path.join(OUT, 'narration', f'{i}.flac')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v['file'], '-c:a', 'flac', flac], check=True)
        p = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', flac],
                                      capture_output=True, text=True, check=True).stdout)
        lock[i] = {'text': LINES[i], 'duration': round(float(p['format']['duration']), 3), 'sha256': sha256(flac),
                   'spans': spans(flac),
                   'take': {'style': 'indextts2-calm', 'take': v['seed'], 'file': os.path.basename(v['file']),
                            'transcript': v['asr'], 'similarity': round(v['sim'], 3)}}
        print(f"{i}  {lock[i]['duration']:5.2f} s  spans {lock[i]['spans']}  {LINES[i]}")
    meta = {'film': 'redpixel', 'engine': 'IndexTTS2',
            'model': 'IndexTeam/IndexTTS-2 as the MLX bundle aufklarer/IndexTTS2-MLX-fp16',
            'voice': "zh-female-yujie (voice H), cloned from grow1's committed v2 lines s1-4 + g5b, calm preset 0.6",
            'made_with': 'tools/redpixel/voice_takes.py, voice_pick.py, voice_lock.py',
            'approved': "2026-12-02, the user: 「配音可以」 (audition of these takes)"}
    json.dump({**meta, 'lines': lock}, open(os.path.join(OUT, 'narration.lock.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'{len(lock)} lines -> {os.path.relpath(OUT, REPO)}/narration/, narration.lock.json')


if __name__ == '__main__':
    main()
