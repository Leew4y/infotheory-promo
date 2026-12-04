"""Checks for 《苏轼把一个月的钱挂上了房梁》 (dongpo).

    ~/envs/research/bin/python tools/dongpo/check.py [films/dongpo/delivery/dongpo.mp4]

1. Text: every text box over the film (every third frame) inside x 54-1026, y 150-1560 (the 5 % safe area, clear of
   Douyin's bottom caption and right-hand buttons, which sit below y 1560); display text at least 32 px.
2. The story's counts, from out/dongpo/film/state.json: 30 strings on the beam in the opening (a look ahead), none
   from the story's start until he hangs them, 30 once hung, 29 after he lifts one down, 24 after the five days; the
   fork shown only while he uses and hides it; the heap of coins only between the month's start and the hanging.
3. The fork, once tucked away, is covered by the post: in the hiding shot's last frame no pixel differs from the same
   frame rendered without the fork (out/dongpo/film/check_nofork.png, rendered by this script with Blender).
4. The file: 1080x1920, 30 fps, as long as the film, audio as long as the video; loudness -16 +- 0.5 LUFS, true peak
   at most -1 dBTP.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
import timeline as T  # noqa: E402

REPO = film.REPO
errors = []

# ---- 1. text boxes
d = ImageDraw.Draw(Image.new('RGB', (film.W, film.H)))
worst = [10 ** 9, 10 ** 9, 0, 0]
n_boxes = 0
for i in range(0, film.NF, 3):
    for kind, s, f, xy, fill, stroke, sw, k in film.boxes_for(i / film.FPS):
        if kind != 'text':
            continue
        bb = d.textbbox(xy, s, font=f, anchor='ma', stroke_width=sw)
        n_boxes += 1
        worst = [min(worst[0], bb[0]), min(worst[1], bb[1]), max(worst[2], bb[2]), max(worst[3], bb[3])]
        if bb[0] < 54 or bb[2] > 1026 or bb[1] < 150 or bb[3] > 1560:
            errors.append(f'text out of the safe area at {i / film.FPS:.2f}s: {s} {bb}')
        if f.size < 32:
            errors.append(f'text under 32 px: {s}')
print(f'1. text: {n_boxes} boxes on every third frame; union of boxes x {worst[0]}-{worst[2]}, y {worst[1]}-{worst[3]}')

# ---- 2. counts
st = json.load(open(os.path.join(REPO, 'out', 'dongpo', 'film', 'state.json')))
fr = st['frames']


def on_beam(s):
    return sum(1 for x in s['strings'] if x['show'] and x['pos'] is None and x['scale'] > 0.99)


def at(t):
    return fr[min(len(fr) - 1, round(t * 30))]


expect = [(0.5, 30), (T.T_WHO + 0.5, 0), (T.T_PILE + 1.0, 0), (T.STR_APPEAR1 + 0.5, 30), (T.T_FORK + 0.5, 30),
          (T.T_HIDE + 0.5, 29), (T.T_TUBE + 0.5, 24), (T.T_END + 1.0, 24)]
for t, n in expect:
    got = on_beam(at(t))
    print(f'2. strings on the beam at {t:5.2f}s: {got} (expected {n})')
    if got != n:
        errors.append(f'{got} strings on the beam at {t:.2f}s, expected {n}')
fork_frames = [s['t'] for s in fr if s['fork'] is not None]
pile_frames = [s['t'] for s in fr if s['pile']]
print(f'   fork shown {min(fork_frames):.2f}-{max(fork_frames):.2f}s; heap shown {min(pile_frames):.2f}-{max(pile_frames):.2f}s')
if min(fork_frames) < T.T_FORK - 1e-6 or max(fork_frames) >= T.T_DAYS:
    errors.append('fork shown outside the fork and hiding shots')
if min(pile_frames) < T.T_PILE - 1e-6 or max(pile_frames) > T.STR_APPEAR1 + 0.3:
    errors.append('heap shown outside the month-start and hanging shots')

# ---- 3. the fork behind the post
last_hide = round(T.T_DAYS * 30) - 1          # 0-based index of the hiding shot's last frame
full = os.path.join(REPO, 'out', 'dongpo', 'film', 'final', f'f{last_hide + 1:04d}.png')
nofork = os.path.join(REPO, 'out', 'dongpo', 'film', 'check_nofork.png')
if os.path.exists(full):
    r = subprocess.run(['blender', '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'bl_film.py'), '--',
                        '--out', os.path.join(REPO, 'out', 'dongpo', 'film', 'check'), '--frames', str(last_hide + 1), '--nofork'],
                       capture_output=True, text=True)
    if r.returncode:
        errors.append('the no-fork render failed')
    else:
        os.replace(os.path.join(REPO, 'out', 'dongpo', 'film', 'check', f'f{last_hide + 1:04d}.png'), nofork)
        a = np.asarray(Image.open(full).convert('RGB'), np.int16)
        b = np.asarray(Image.open(nofork).convert('RGB'), np.int16)
        diff = np.abs(a - b).max(-1)
        print(f'3. fork tucked away: {int((diff > 8).sum())} pixels differ by more than 8/255 from the frame without the fork '
              f'(largest difference {int(diff.max())})')
        if (diff > 8).sum() > 0:
            errors.append('the hidden fork shows')
else:
    print('3. skipped: no final render yet')

# ---- 4. the file
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'films', 'dongpo', 'delivery', 'dongpo.mp4')
if os.path.exists(path):
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate,duration',
                                    '-of', 'json', path], capture_output=True, text=True).stdout)['streams']
    v = next(s for s in pr if s['codec_type'] == 'video')
    a = next(s for s in pr if s['codec_type'] == 'audio')
    print(f"4. {v['width']}x{v['height']}, {v['r_frame_rate']} fps, video {float(v['duration']):.3f}s, audio {float(a['duration']):.3f}s")
    if (v['width'], v['height'], v['r_frame_rate']) != (1080, 1920, '30/1'):
        errors.append('video format')
    if abs(float(v['duration']) - T.DUR) > 0.05 or abs(float(a['duration']) - T.DUR) > 0.05:
        errors.append('duration')
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-map', '0:a', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    summ = out[out.rindex('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1))
    peak = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', summ).group(1))
    print(f'   audio {lufs:.1f} LUFS, true peak {peak:.1f} dBTP')
    if abs(lufs + 16) > 0.5 or peak > -1.0:
        errors.append('audio loudness')
else:
    print('4. skipped: no delivered file yet')

if errors:
    print('\n'.join('FAIL ' + e for e in errors))
    sys.exit(1)
print('all checks passed')
