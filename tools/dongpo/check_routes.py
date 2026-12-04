"""Checks for the three route samples, by numbers, and the phone-size comparison (sheet + side-by-side clip).

    ~/envs/research/bin/python tools/dongpo/check_routes.py
      -> prints the checks; films/dongpo/docs/routes_sheet.jpg, routes_side_by_side.mp4

1. C with no light (out/dongpo/C/off) equals A in every frame, each channel within 1/255.
2. C lit differs from A (by more than 1/255) only where shadowed: there, each pixel is its colour at the 0.78 step.
3. A moves in whole art cells: each frame is the previous one shifted by a whole number of rows (no sub-cell drift).
4. B: on-screen size (page px) of one art cell per layer, min and max over the 90 frames (from metrics.json).
5. The three clips: 1080 x 1920, 30 fps, 90 frames.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import art  # noqa: E402
from route_flat import N  # noqa: E402
from scenes import font  # noqa: E402

DOCS = os.path.join(art.REPO, 'films', 'dongpo', 'docs')
CLIPS = {'A': 'route_A_flat.mp4', 'B': 'route_B_hd2d.mp4', 'C': 'route_C_ortho.mp4'}
LABEL = {'A': 'A 平面（现在的做法）', 'B': 'B HD-2D 整幅渲染', 'C': 'C 正交 · 像素网格'}
errors = []


def load(p):
    return np.asarray(Image.open(p).convert('RGB')).astype(np.int16)


# 1, 2
worst_off, shadow_share, bad_shadow = 0, [], 0
for i in range(1, N + 1):
    a = load(os.path.join(art.OUT, 'A', f'f{i:04d}.png'))
    off = load(os.path.join(art.OUT, 'C', 'off', f'f{i:04d}.png'))
    q = load(os.path.join(art.OUT, 'C', f'f{i:04d}.png'))
    worst_off = max(worst_off, int(np.abs(a - off).max()))
    diff = np.abs(q - a).max(-1) > 1
    shade = np.round(off * 0.78)
    ok = np.abs(q - shade).max(-1) == 0
    bad_shadow += int((diff & ~ok).sum())
    shadow_share.append(diff.mean())
print(f'1. C without light vs A: largest channel difference over {N} frames = {worst_off}/255')
if worst_off > 1:
    errors.append('C without light does not reproduce A')
print(f'2. C lit vs A: {min(shadow_share):.1%}-{max(shadow_share):.1%} of pixels shaded per frame; '
      f'{bad_shadow} changed pixels that are not A at the 0.78 step')
if bad_shadow:
    errors.append('C lit changes pixels other than by shading')

# 3
prev, steps = None, []
for i in range(1, N + 1):
    a = load(os.path.join(art.OUT, 'A', f'f{i:04d}.png'))
    if prev is not None:
        found = [s for s in range(0, 12) if np.array_equal(prev[:art.VIEW - s], a[s:])]
        if not found:
            errors.append(f'A frame {i} is not a whole-row shift of frame {i - 1}')
        else:
            steps.append(found[0])
    prev = a
print(f'3. A: every frame a whole-row shift of the previous one; largest step {max(steps)} rows, total {sum(steps)} rows')

# 4
m = json.load(open(os.path.join(art.OUT, 'B', 'metrics.json')))
rng = {}
for f, layers in m.items():
    for k, (lo, hi) in layers.items():
        r = rng.setdefault(k, [lo, hi, f, f])
        if lo < r[0]:
            r[0], r[2] = lo, f
        if hi > r[1]:
            r[1], r[3] = hi, f
print('4. B, page px per art cell (flat routes: 8):')
for k, (lo, hi, flo, fhi) in rng.items():
    print(f'   {k:8s} {lo:5.1f} (frame {flo}) to {hi:5.1f} (frame {fhi})')

# 5
for r, name in CLIPS.items():
    p = os.path.join(DOCS, name)
    out = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_entries',
                          'stream=width,height,r_frame_rate,nb_read_frames', '-of', 'csv=p=0', p],
                         capture_output=True, text=True).stdout.strip()
    print(f'5. {r} {name}: {out}')
    if out != '1080,1920,30/1,90':
        errors.append(f'{name}: {out}')


# ---------------------------------------------------------------- phone-size comparison
def frame_img(r, i):
    if r == 'B':
        return Image.open(os.path.join(art.OUT, 'B', f'f{i:04d}.png')).convert('RGB').resize((360, 640), Image.LANCZOS)
    return Image.open(os.path.join(art.OUT, r, f'f{i:04d}.png')).convert('RGB').resize((360, 640), Image.NEAREST)


BAND = 70
sheet = Image.new('RGB', (3 * 360 + 4 * 12, 3 * (640 + BAND) + 12), (24, 22, 28))
d = ImageDraw.Draw(sheet)
for row, r in enumerate('ABC'):
    y = 12 + row * (640 + BAND)
    d.text((12, y + 14), LABEL[r], font=font(34, 900), fill=(245, 242, 234))
    for col, i in enumerate((1, 45, 90)):
        sheet.paste(frame_img(r, i), (12 + col * 372, y + BAND - 8))
sheet.save(os.path.join(DOCS, 'routes_sheet.jpg'), quality=90)
print(os.path.join(DOCS, 'routes_sheet.jpg'))

out = os.path.join(DOCS, 'routes_side_by_side.mp4')
ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x700', '-r', '30',
                       '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', out], stdin=subprocess.PIPE)
for rep in range(2):                     # twice through, so it can be watched on a phone without replaying
    for i in range(1, N + 1):
        im = Image.new('RGB', (1080, 700), (24, 22, 28))
        dd = ImageDraw.Draw(im)
        for col, r in enumerate('ABC'):
            im.paste(frame_img(r, i), (col * 360, 60))
            dd.text((col * 360 + 180, 14), r, font=font(36, 900), fill=(245, 242, 234), anchor='ma')
        ff.stdin.write(np.asarray(im).tobytes())
ff.stdin.close()
ff.wait()
print(out)

if errors:
    print('\n'.join('FAIL ' + e for e in errors))
    sys.exit(1)
print('all checks passed')
