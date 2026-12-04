"""Phone test for the waterfall illusion (motion aftereffect), before any film is built.

A pixel waterfall between two rock walls falls steadily for ADAPT seconds while the viewer keeps their eyes on a red
cross; then the very same picture stops and is held for HOLD seconds. If the illusion works on a phone, the stopped
water seems to creep upwards during the hold. Nothing moves over the water during the hold; the text sits above it.

    ~/envs/research/bin/python tools/waterfall/test_clip.py [adapt_s] [hold_s] [--old]  -> out/waterfall/test_<adapt>s.mp4

The user watched the first version (water_tile, 2026-12-01: 「Yes, it moved up」); --old makes that one again. The
default is now white_tile, the redrawn water the film uses; the user saw the illusion with it in the film (20 s watch,
2026-12-02: 「20s会」), not in this clip.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene import FALL_PAL  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
FONT = os.path.join(REPO, '.cache', 'fonts', 'NotoSansSC[wght].ttf')
W, H, FPS = 1080, 1920, 30
S = 6                                   # page px per art px
_ARGS = [a for a in sys.argv[1:] if not a.startswith('--')] if __name__ == '__main__' else []
ADAPT = float(_ARGS[0]) if len(_ARGS) > 0 else 30.0
HOLD = float(_ARGS[1]) if len(_ARGS) > 1 else 10.0
SPEED = 9                               # page px per frame = 270 px/s (about 3 degrees/s at 30 cm on a 6.5 cm-wide screen)
WX0, WX1, WY0, WY1 = 240, 840, 420, 1560   # the water, page px
CROSS = (540, 990)

INK = (29, 26, 36)
WATER = np.array([(22, 52, 86), (38, 92, 140), (86, 156, 206), (196, 230, 246), (246, 252, 255)], np.uint8)
ROCK = np.array([(44, 40, 46), (70, 64, 70), (100, 92, 96), (132, 124, 122)], np.uint8)


def font(size, weight=900):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([weight])
    return f


def quant(a, levels):
    """Values to palette indices by equal-population thresholds."""
    q = np.quantile(a, np.linspace(0, 1, levels + 1)[1:-1])
    return np.searchsorted(q, a)


def water_tile(seed=7):
    """Art-px water texture, tileable vertically: blobs (the motion signal) over faint vertical streaks."""
    rng = np.random.default_rng(seed)
    aw, ah = (WX1 - WX0) // S, 400
    blobs = gaussian_filter(rng.standard_normal((ah, aw)), (1.2, 1.8), mode='wrap')
    streaks = gaussian_filter(rng.standard_normal(aw), 1.5, mode='wrap')[None, :]
    idx = quant(blobs + 0.35 * streaks, len(WATER))
    return np.repeat(np.repeat(WATER[idx], S, 0), S, 1)            # page px, (2400, 600, 3)


def white_tile(seed=31):
    """Art-px water drawn the way pixel-art waterfalls usually are (redrawn 2026-12-02 after the user found both
    water_tile and an intermediate blue redraw ugly): mostly white and pale sheets 3-8 art px wide, darker within 9 px of
    the edges; down nearly every column, thin (1 art px) darker streaks 4-14 px long with 3-15 px between them, each
    ending in a white drop; 140 small horizontal white flecks. The streak ends, drops and flecks are the horizontal
    edges that carry the downward motion. Tileable vertically (streaks wrap)."""
    rng = np.random.default_rng(seed)
    aw, ah = (WX1 - WX0) // S, 400
    idx = np.zeros((ah, aw), int)
    d_edge = np.minimum(np.arange(aw), aw - 1 - np.arange(aw))
    c = 0
    while c < aw:                                                    # sheets
        w = int(rng.integers(3, 9))
        idx[:, c:c + w] = 4 if rng.random() < .55 else 3
        c += w
    idx[:, d_edge < 9] = np.minimum(idx[:, d_edge < 9], 3)
    idx[:, d_edge < 5] = 2
    idx[:, d_edge < 2] = 1
    for c in range(aw):                                              # streaks, each with a white drop below its end
        if rng.random() < .1 and d_edge[c] >= 5:
            continue
        y = int(rng.integers(0, ah))
        end = y + ah
        while y < end:
            n = int(rng.integers(4, 15))
            body = idx[y % ah, c]
            dark = max(body - (2 if (d_edge[c] < 9 or rng.random() < .3) else 1), 0)
            for k in range(n):
                idx[(y + k) % ah, c] = min(idx[(y + k) % ah, c], dark)
            idx[(y + n) % ah, c] = 4
            y += n + 1 + int(rng.integers(3, 16))
    for _ in range(140):                                             # flecks
        yy, xx, n = int(rng.integers(0, ah)), int(rng.integers(8, aw - 11)), int(rng.integers(2, 4))
        idx[yy, xx:xx + n] = 4
    return np.repeat(np.repeat(FALL_PAL[idx], S, 0), S, 1)          # page px, (2400, 600, 3)


def background(seed=3):
    """Static scene: sky, cliff lip, rock walls, a dark pool; drawn in art px, scaled up."""
    rng = np.random.default_rng(seed)
    aw, ah = W // S, H // S
    img = np.zeros((ah, aw, 3), np.uint8)
    img[:] = (24, 30, 52)                                            # night sky
    img[: ah // 12] = (18, 22, 40)
    rock = quant(gaussian_filter(rng.standard_normal((ah, aw)), 1.0), len(ROCK))
    img[WY0 // S - 4:] = ROCK[rock[WY0 // S - 4:]]                   # cliff and walls
    img[WY1 // S:] = (14, 26, 40)                                    # pool
    pool = gaussian_filter(rng.standard_normal((ah - WY1 // S, aw)), (0.6, 2.0))
    img[WY1 // S:][pool > 0.25] = (40, 70, 100)
    return np.repeat(np.repeat(img, S, 0), S, 1)


def overlay(lines):
    """Text above the water and the fixation cross, as an RGBA layer."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 120
    for s, size, fill in lines:
        d.text((W // 2, y), s, font=font(size), fill=fill, anchor='ma', stroke_width=size // 8, stroke_fill=INK)
        y += round(size * 1.25)
    x, y = CROSS
    for w, col in ((14, INK), (8, (230, 40, 40))):
        d.rectangle((x - 30 - w // 2 + 4, y - w // 2, x + 30 + w // 2 - 4, y + w // 2), fill=col)
        d.rectangle((x - w // 2, y - 30 - w // 2 + 4, x + w // 2, y + 30 + w // 2 - 4), fill=col)
    return im


def main():
    os.makedirs(os.path.join(REPO, 'out', 'waterfall'), exist_ok=True)
    old = '--old' in sys.argv
    out = os.path.join(REPO, 'out', 'waterfall', f'test_{ADAPT:g}s{"_old" if old else ""}.mp4')
    tile = water_tile() if old else white_tile()
    bg = background()
    n_adapt, n_hold = round(ADAPT * FPS), round(HOLD * FPS)
    beep = ADAPT
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-f', 'lavfi', '-i',
                            f"aevalsrc='0.25*sin(2*PI*880*t)*between(t,{beep},{beep + 0.18})':s=48000:d={ADAPT + HOLD}",
                            '-c:v', 'libx264', '-crf', '18', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
                            '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache = {}
    th = tile.shape[0]
    for i in range(n_adapt + n_hold):
        k = min(i, n_adapt - 1)                                      # the hold repeats the last falling frame
        off = (k * SPEED) % th
        rows = (np.arange(WY1 - WY0) - off) % th                     # content moves down as off grows
        frame = bg.copy()
        frame[WY0:WY1, WX0:WX1] = tile[rows]
        if i < n_adapt:
            key = ('a', int(ADAPT - i / FPS + 0.999))
            lines = [('眼睛盯住红十字 别动', 60, (255, 255, 255)), (f'{key[1]}', 110, (255, 214, 90))]
        else:
            key = ('h',)
            lines = [('水停了', 60, (255, 255, 255)), ('它是不是在往上爬？', 76, (255, 214, 90))]
        if key not in cache:
            cache[key] = overlay(lines)
        im = Image.fromarray(frame)
        im.paste(cache[key], (0, 0), cache[key])
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    print(out, f'{os.path.getsize(out) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
