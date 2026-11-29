"""Checks for 《他从你眼前消失了》 on the rendered film and on frame(t).

    ~/envs/research/bin/python tools/blindspot/check.py [film.mp4]

1. Text placement: every say() call over the whole film (frame(t) re-run with say() wrapped) has its box inside
   x 24-930, y 150-1560 (clear of Douyin's right buttons and bottom caption), and no text under 32 px.
2. The test hold: from T_HOLD to T_GONE every frame of frame(t) is identical except the "+" (pixel-exact), and in
   the encoded film the 300 x 300 px round the figure differs by at most a few levels (compression).
3. The file: 1080x1920, 30 fps, duration DUR, audio and video the same length.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
from timeline import DUR, T_HOLD, T_GONE  # noqa: E402

errors = []

# ---- 1. text boxes
boxes = []
_orig = film.say


def _say(d, xy, s, size, fill=film.INK, weight=900, anchor='la'):
    bb = d.textbbox(xy, s, font=film.font(size, weight), anchor=anchor)
    boxes.append((round(_t, 3), s, size, bb))
    return _orig(d, xy, s, size, fill, weight, anchor)


film.say = _say
_t = 0.0
for i in range(0, int(DUR * film.FPS), 3):   # every third frame
    _t = i / film.FPS
    film.frame(_t)
film.say = _orig
seen = {}
for t, s, size, (x0, y0, x1, y1) in boxes:
    key = (s, size, x0, y0, x1, y1)
    if key in seen:
        continue
    seen[key] = t
    if x0 < 24 or x1 > 930 or y0 < 150 or y1 > 1560:
        errors.append(f'text outside the safe area at {t:.2f}s: 「{s}」 box {x0},{y0}-{x1},{y1}')
    if size < 32:
        errors.append(f'text under 32 px at {t:.2f}s: 「{s}」 {size}px')
print(f'text: {len(seen)} distinct placements checked')

# ---- 2. the hold, on frame(t): the whole frame except the "+" is identical from T_HOLD to T_GONE
cx, cy = film.CROSS
mask = np.ones((film.H, film.W), bool)
mask[cy - 44:cy + 45, cx - 44:cx + 45] = False
ref = None
n = 0
for i in range(int(np.ceil(T_HOLD * film.FPS)), int(np.floor(T_GONE * film.FPS))):
    a = np.asarray(film.frame(i / film.FPS))
    if ref is None:
        ref = a
    elif not np.array_equal(a[mask], ref[mask]):
        ys, xs = np.nonzero(np.any(a != ref, axis=2) & mask)
        errors.append(f'the frame changes outside the "+" at {i / film.FPS:.3f}s during the test (x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()})')
        break
    n += 1
print(f'hold: {n} frames compared (all but the "+")')
reg = (film.FIG_CX - 150, film.FIG_FEET - 60 - 150, film.FIG_CX + 150, film.FIG_FEET - 60 + 150)

# ---- 3. the file
path = sys.argv[1] if len(sys.argv) > 1 else None
if path:
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate,duration',
                                    '-of', 'json', path], capture_output=True, text=True).stdout)
    st = {s['codec_type']: s for s in pr['streams']}
    v, a = st.get('video'), st.get('audio')
    if not v or (v['width'], v['height']) != (1080, 1920) or v['r_frame_rate'] != '30/1':
        errors.append(f'video stream: {v}')
    if not a:
        errors.append('no audio stream')
    else:
        dv, da = float(v['duration']), float(a['duration'])
        if abs(dv - DUR) > 0.05 or abs(da - dv) > 0.05:
            errors.append(f'durations: video {dv:.3f}s, audio {da:.3f}s, film {DUR}s')
    # the hold in the encoded file: largest difference from the first held frame
    x0, y0, x1, y1 = reg
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{T_HOLD + 0.05:.3f}', '-t', f'{T_GONE - T_HOLD - 0.1:.3f}', '-i', path,
                          '-vf', f'crop={x1 - x0}:{y1 - y0}:{x0}:{y0},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, y1 - y0, x1 - x0).astype(int)
    dmax = int(np.abs(fr - fr[0]).max())
    print(f'encoded hold: {len(fr)} frames, largest pixel difference {dmax} levels')
    if dmax > 6:
        errors.append(f'the encoded film changes round the figure during the test by {dmax} levels')

if errors:
    print('\n'.join('FAIL ' + e for e in errors))
    sys.exit(1)
print('all checks passed')
