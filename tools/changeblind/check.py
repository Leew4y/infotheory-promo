"""Checks for 《有样东西一直在变，你发现了吗》 on frame(t) and on the delivered file.

    ~/envs/research/bin/python tools/changeblind/check.py [films/changeblind/delivery/changeblind.mp4]

1. Text: every say() box over the whole film (every third frame) inside x 24-930, y 150-1560 (clear of Douyin's right
   buttons and bottom caption); display text at least 32 px.
2. The challenge (0 s to time's up), on frame(t) before encoding: every pixel that differs from frame 0 is either in a
   distractor's box (the window's cloud, the clock, the cat's tail, her and the stamp marks, the steam, the text block,
   whose anti-aliased glyph edges blend with the wall and so follow it) or has exactly the wall's or the skirting's colour of that moment; and the wall colour never moves more than
   one level per channel from one frame to the next (the change has no visible step of its own before encoding).
3. The file: 1080x1920, 30 fps, as long as the film, audio as long as the video; loudness of the encoded audio
   -16 +- 0.5 LUFS and true peak at most -1 dBTP (ffmpeg ebur128).
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
import office  # noqa: E402
from timeline import DUR, T_UP  # noqa: E402

errors = []

# ---- 1. text boxes
boxes = []
_orig = film.say


def _say(d, xy, s, size, fill=film.INK, weight=900, anchor='ma'):
    bb = d.textbbox(xy, s, font=office.font(size, weight), anchor=anchor)
    boxes.append((round(_t, 3), s, size, bb))
    return _orig(d, xy, s, size, fill, weight, anchor)


film.say = _say
_t = 0.0
for i in range(0, round(DUR * film.FPS), 3):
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

# ---- 2. the challenge
S, DY = office.S, office.DY


def art_box(x0, y0, x1, y1):
    """Art cells (office.py coordinates, before the DY shift) to a page-pixel box, inclusive."""
    return (x0 * S, (y0 + DY) * S, (x1 + 1) * S - 1, (y1 + DY + 1) * S - 1)


acc = office.ACC
ax0 = 76 - acc.w // 2
DISTRACT = [
    art_box(11, 73, 47, 105),                      # the window's glass (the cloud)
    art_box(91, 69, 113, 91),                      # the clock (second hand)
    art_box(122, 105, 126, 110),                   # the cat's tail
    art_box(ax0 - 1, 148 - acc.h - 1, ax0 + acc.w, 149),   # her (she dips while stamping)
    art_box(92, 131, 108, 134),                    # the stamp marks
    art_box(111, 118, 119, 128),                   # the steam
    (0, 150, film.W - 1, 545),                     # the challenge text and 「还剩 N 秒」: anti-aliased glyph edges blend with the wall
]
mask = np.zeros((film.H, film.W), bool)
for x0, y0, x1, y1 in DISTRACT:
    mask[y0:y1 + 1, x0:x1 + 1] = True

ref = np.asarray(film.frame(0.0)).astype(np.int16)
prev_wall = None
worst_step = 0
n = 0
for i in range(0, round(T_UP * film.FPS)):
    t = i / film.FPS
    a = np.asarray(film.frame(t)).astype(np.int16)
    wall = np.array(office.lerp(film.WALL0, film.WALL1, film.wall_k(t)))
    sk = np.array(office.lerp(office.SKIRT0, office.SKIRT1, (wall[0] - film.WALL0[0]) / (film.WALL1[0] - film.WALL0[0])))
    diff = np.any(a != ref, axis=2) & ~mask
    is_wall = np.all(a == wall, axis=2) | np.all(a == sk, axis=2)
    bad = diff & ~is_wall
    if bad.any():
        ys, xs = np.nonzero(bad)
        errors.append(f'at {t:.3f}s something other than the wall changed (x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()})')
        break
    if prev_wall is not None:
        worst_step = max(worst_step, int(np.max(np.abs(wall - prev_wall))))
    prev_wall = wall
    n += 1
if worst_step > 1:
    errors.append(f'the wall colour jumps by {worst_step} levels between two frames')
print(f'challenge: {n} frames compared with frame 0; largest wall step between frames {worst_step} level(s)')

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
        e = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-map', '0:a:0', '-af',
                            'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        summary = e[e.rfind('Summary:'):]
        lufs = float(re.search(r'I:\s+(-?\d+\.\d)', summary).group(1))
        tp = float(re.search(r'Peak:\s+(-?\d+\.\d)', summary).group(1))
        print(f'file: {dv:.3f}s, {lufs} LUFS, true peak {tp} dBTP')
        if abs(lufs + 16) > 0.5 or tp > -1.0:
            errors.append(f'loudness {lufs} LUFS, true peak {tp} dBTP (want -16 +- 0.5, <= -1)')

if errors:
    print('\n'.join('FAIL ' + e for e in errors))
    sys.exit(1)
print('all checks passed')
