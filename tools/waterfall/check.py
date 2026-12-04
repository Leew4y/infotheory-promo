"""Checks for 《盯住它 20 秒，停下的瀑布会往上爬》 (waterfall).

    ~/envs/research/bin/python tools/waterfall/check.py [films/waterfall/delivery/waterfall.mp4]

1. Text: every text box (every third frame) inside x 54-1026, y 150-1560 (the 5 % safe area, clear of Douyin's
   bottom caption and right-hand buttons); display text at least 32 px; while the water falls or stands still, no text
   box reaches into the water (y >= 420 between x 240 and 840) except the why card after the illusion.
2. The stimulus: the texture is test_clip.white_tile() (the redrawn water the user saw work in the film; the phone
   test of 2026-12-01 used the older water_tile), at the tested speed and cross place; while it falls the water moves
   exactly 9 px down per frame; nothing drawn over the water changes while it falls.
3. The stop: from the stop to the why card (20-27.5 s with 8 bars) everything below the top text is the same in every rendered
   frame, except her stopwatch's flash in the first 0.4 s; until the water falls again, everything outside the card is
   the same. In the delivered file (decoded): x264 refines the held
   picture once in the first frames after the stop's keyframe (with the blue redraw of 12-01, 0.08 % of the water's pixels in
   the next frame); that step is allowed in under 0.2 % of the pixels within the first 0.1 s. From 0.1 s on, no pixel
   changes by more than 8/255 from one frame to the next, and against the frame at 0.1 s the water differs by less
   than 0.1/255 on average and in under 0.01 % of its pixels by more than 8/255.
4. The file: 1080x1920, 30 fps, as long as the film, audio as long as the video; loudness -16 +- 0.5 LUFS, true peak at
   most -1 dBTP; size under the 10.4 MB the upload tool takes in one call.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
from PIL import ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
import test_clip as TC  # noqa: E402
import timeline as T  # noqa: E402

REPO = film.REPO
errors = []
W, H, FPS = film.W, film.H, film.FPS
WX0, WX1, WY0, WY1 = film.WX0, film.WX1, film.WY0, film.WY1

# ---- 1. text boxes, recorded by wrapping the film's say()
boxes = []
_say = film.say


def say_rec(d, xy, s, size, fill=film.WHITE, weight=900, stroke=True):
    sw = max(3, size // 9) if stroke else 0
    boxes.append((s, size, d.textbbox(xy, s, font=film.font(size, weight), anchor='ma', stroke_width=sw)))
    _say(d, xy, s, size, fill, weight, stroke)


film.say = say_rec
n_boxes, worst = 0, [10 ** 9, 10 ** 9, 0, 0]
for i in range(0, round(T.DUR * FPS), 3):
    t = i / FPS
    film._OVER.clear()
    boxes.clear()
    film.overlay(t)
    in_card = T.T_WHY <= t < T.T_SHARE
    for s, size, bb in boxes:
        n_boxes += 1
        worst = [min(worst[0], bb[0]), min(worst[1], bb[1]), max(worst[2], bb[2]), max(worst[3], bb[3])]
        if bb[0] < 54 or bb[2] > 1026 or bb[1] < 150 or bb[3] > 1560:
            errors.append(f'text out of the safe area at {t:.2f}s: {s} {bb}')
        if size < 32:
            errors.append(f'text under 32 px: {s}')
        if not in_card and bb[3] > WY0 and bb[2] > WX0 and bb[0] < WX1:
            errors.append(f'text over the water at {t:.2f}s: {s} {bb}')
film.say = _say
film._OVER.clear()
print(f'1. text: {n_boxes} boxes on every third frame; union x {worst[0]}-{worst[2]}, y {worst[1]}-{worst[3]}')

# ---- 2. the stimulus
assert film.TC is TC and (film.SPEED, film.CROSS) == (TC.SPEED, TC.CROSS) == (9, (540, 990))
assert (WX0, WX1, WY0, WY1) == (240, 840, 420, 1560)
assert np.array_equal(film._TILE, TC.white_tile()), 'the film does not use white_tile'
bad = 0
for i in range(1, film.N_STOP):
    a, b = film.water(i - 1), film.water(i)
    if not np.array_equal(b[9:], a[:-9]):
        bad += 1
print(f'2. falling frames where the water is not the previous frame moved 9 px down: {bad} of {film.N_STOP - 1}')
if bad:
    errors.append('water does not move 9 px per frame')
band = (slice(WY0, WY1), slice(WX0, WX1))
ref = np.asarray(film.overlay(0.0))[band]
changed = [n for n in range(1, int(T.T_STOP)) if not np.array_equal(np.asarray(film.overlay(n + .5))[band], ref)]
print(f'   overlay over the water while it falls: changes at {changed or "no second"}')
if changed:
    errors.append('something drawn over the water changes while it falls')
vig = film._VIG_W[..., 0]
print(f'   the vignette darkens the water by at most {100 * (1 - vig.min()):.1f} % (bottom corners), the same in every frame')

# ---- 3. the stop
held = np.asarray(film.frame((film.N_STOP - 1) / FPS))
diff_band, diff_out = 0, 0
for i in range(film.N_STOP, film.N_SHARE):
    f = np.asarray(film.frame(i / FPS))
    t = i / FPS
    if t < T.T_WHY:
        m = np.ones((H, W), bool)
        m[:WY0] = False                       # the top text changes
        if t < T.T_STOP + .4:
            m[1100:1560, :240] = False        # the stopwatch's flash
        diff_band = max(diff_band, int(np.abs(f[m].astype(int) - held[m]).max()))
    else:
        m = np.ones((H, W), bool)
        m[film.CARD[0]:film.CARD[1] + 1, 84:997] = False
        m[:WY0] = False                       # the top text changes
        m[1100:1560, :240] = False            # her face (happy at the end is after the hold)
        diff_out = max(diff_out, int(np.abs(f[m].astype(int) - held[m]).max()))
print(f'3. {T.T_STOP:g}-{T.T_WHY:g} s: largest change below the top text against the held frame {diff_band}; '
      f'{T.T_WHY:g}-{T.T_SHARE:g} s outside the card: {diff_out}')
if diff_band or diff_out:
    errors.append('the stopped water changes')

# ---- 4. the file
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'films', 'waterfall', 'delivery', 'waterfall.mp4')
if os.path.exists(path):
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate,duration',
                                    '-of', 'json', path], capture_output=True, text=True).stdout)['streams']
    v = next(s for s in pr if s['codec_type'] == 'video')
    a = next(s for s in pr if s['codec_type'] == 'audio')
    size = os.path.getsize(path) / 1e6
    print(f"4. {v['width']}x{v['height']}, {v['r_frame_rate']} fps, video {float(v['duration']):.3f}s, audio {float(a['duration']):.3f}s, {size:.1f} MB")
    if (v['width'], v['height'], v['r_frame_rate']) != (1080, 1920, '30/1'):
        errors.append('video format')
    if abs(float(v['duration']) - T.DUR) > 0.05 or abs(float(a['duration']) - T.DUR) > 0.05:
        errors.append('duration')
    if size > 10.4:
        errors.append(f'{size:.1f} MB is over the 10.4 MB upload cap')
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-map', '0:a', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    summ = out[out.rindex('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1))
    peak = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', summ).group(1))
    print(f'   audio {lufs:.1f} LUFS, true peak {peak:.1f} dBTP')
    if abs(lufs + 16) > 0.5 or peak > -1.0:
        errors.append('audio loudness')
    # the hold as decoded from the file: frames from the last falling one to the card, the water area against the first
    i0, i1 = film.N_STOP - 1, round(T.T_WHY * FPS)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', f"select='between(n,{i0},{i1 - 1})'", '-fps_mode', 'passthrough',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    wat = fr[:, WY0:WY1, WX0:WX1].astype(int)
    stop = np.abs(wat[1] - wat[0])                     # the last falling frame against the first held one (same picture)
    settle = 3                                         # frames after the stop's keyframe in which x264 may refine (0.1 s)
    early = np.abs(wat[2:2 + settle] - wat[1])
    early_big = (early.max(-1) > 8).mean(axis=(1, 2)).max()
    late = np.abs(wat[1 + settle:] - wat[1 + settle])  # every later held frame against the frame at 0.1 s
    late_big = (late.max(-1) > 8).mean(axis=(1, 2)).max()
    step = int(np.abs(np.diff(wat[1 + settle:], axis=0)).max())
    print(f'   decoded hold ({len(fr) - 1} frames, {(i0 + 1) / FPS:.2f}-{(i1 - 1) / FPS:.2f} s): in the first 0.1 s the codec '
          f'refines {100 * early_big:.3f} % of the water\'s pixels by more than 8/255; from 0.1 s on, against the frame at '
          f'0.1 s, mean difference at most {late.mean(axis=(1, 2, 3)).max():.3f}/255, pixels off by more than 8/255 at most '
          f'{100 * late_big:.3f} %, largest change from one frame to the next {step}/255; at the stop (same picture, '
          f're-encoded as a keyframe) mean {stop.mean():.2f}, largest {int(stop.max())}')
    if early_big > .002 or late.mean(axis=(1, 2, 3)).max() > .1 or late_big > .0001 or step > 8:
        errors.append('the decoded held water changes')
else:
    print('4. skipped: no delivered file yet')

if errors:
    print('\n'.join('FAIL ' + e for e in errors))
    sys.exit(1)
print('all checks passed')
