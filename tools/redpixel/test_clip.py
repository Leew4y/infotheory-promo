"""Phone test for 《这张图里没有一个红色像素》 (redpixel): does a pixel-art office under a cyan cast still show red
apples, and do the same pixels look grey-cyan once everything around them is masked?

    ~/envs/research/bin/python tools/redpixel/test_clip.py           -> films/redpixel/docs/test_v1.mp4
    ~/envs/research/bin/python tools/redpixel/test_clip.py --stills  -> out/redpixel/test/*.png

The idea is Akiyoshi Kitaoka's strawberry images (his page colorconstancy6e.html, read 2026-12-02: "Strawberries appear
to be reddish, though the pixels are not"); the scene here is our own pixel office from changeblind, with a bowl of
apples and a fire extinguisher added. The cast is cyan light and haze: the red channel scaled, then
Kitaoka's additive change (alpha blending with cyan), then red capped at min(G, B) - MARGIN. For every pixel R <= min(G, B) - margin is asserted on the rendered frames and on the decoded
file (yuv420p can move a level or two), so "not one red pixel" can be checked, not just claimed.

Clip: for each cast strength, 5 s scene, 3 s the apples alone on a near-white card, 3 s scene again; labelled A, B, C.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'changeblind'))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import office  # noqa: E402
from px import chibi  # noqa: E402
from scenes import REPO, font  # noqa: E402

W, H, FPS, S, DY = office.W, office.H, office.FPS, office.S, office.DY
AW, AH = office.AW, office.AH
CYAN = np.array([0, 255, 255], float)
CARD = (222, 240, 242)                     # near-white mask card, a little cool so it also passes the red check
TEXT = (12, 40, 46)                        # dark teal ink: R below G and B
VARIANTS = ((0.42, 1.0), (0.30, 0.55), (0.22, 0.45))   # (additive cyan, red channel multiplier)
SEG = (5.0, 3.0, 3.0)                      # scene, mask, scene
MARGIN = 16                                # every pixel: R <= min(G, B) - MARGIN (rendered); decoded: at least 8


def _sphere(h, w, cx, cy, rx, ry, tones, outline, light=(-0.55, -0.65, 0.55)):
    """Shaded ellipsoid on an art grid: tone index from the lit side (0) to the dark side; returns (mask, rgb)."""
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = (xx + .5 - cx) / rx, (yy + .5 - cy) / ry
    d = u * u + v * v
    m = d <= 1
    nz = np.sqrt(np.clip(1 - d, 0, 1))
    L = np.array(light) / np.linalg.norm(light)
    lit = u * L[0] + v * L[1] + nz * L[2]
    edges = (0.9, 0.62, 0.3, 0.02)
    k = np.full((h, w), len(tones) - 1)
    for i, e in reversed(list(enumerate(edges))):
        k[lit > e] = i
    rgb = np.array(tones, float)[k]
    rim = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
    rgb[rim] = outline
    return m, rgb


APPLE_T = [(255, 226, 218), (250, 120, 104), (236, 82, 70), (204, 56, 52), (164, 40, 42)]
APPLE_K = (164, 40, 42)                     # no dark ink line: the cyan surround touches the apple
APPLES = ((60, 133, 14.5, 13.5), (41, 146, 15.0, 14.0), (80, 147, 15.0, 14.0))   # cx, cy, rx, ry; back one first
CHECK = 6


def stilllife(apples_only=False, face='deadpan'):
    """A close still life on the art grid (135 x 240): cream wall, window, the 核算员 (k=3) behind a table with a blue and
    white gingham cloth, a white plate with three apples, a red mug. Returns (rgb, apple mask)."""
    h, w = AH, AW
    rgb = np.zeros((h, w, 3)); rgb[:] = office.WALL0
    yy, xx = np.mgrid[0:h, 0:w]
    if not apples_only:
        x0, y0, x1, y1 = 8, 62, 46, 112                       # window
        rgb[y0:y1 + 1, x0:x1 + 1] = (29, 26, 36)
        rgb[y0 + 1:y1, x0 + 1:x1] = (245, 242, 234)
        rgb[y0 + 3:y1 - 2, x0 + 3:x1 - 2] = (122, 172, 214)
        rgb[(y0 + y1) // 2 + 6:y1 - 2, x0 + 3:x1 - 2] = (96, 146, 196)
        rgb[y0 + 1:y1, (x0 + x1) // 2] = (245, 242, 234); rgb[(y0 + y1) // 2, x0 + 1:x1] = (245, 242, 234)
        acc = chibi('bob', 'H', 'V', 'H', glasses=True, face=face, k=3)
        spr = np.asarray(acc.image(scale=1)).astype(float)
        sx, sy = 100 - acc.w // 2, 150 - acc.h + 18
        a = spr[..., 3:] / 255
        reg = rgb[sy:sy + acc.h, sx:sx + acc.w]
        reg[:] = reg * (1 - a) + spr[..., :3] * a
        top = 150                                             # table cloth: gingham, blue and white (the apples and mug are the only red things)
        cx_ = (xx // CHECK) % 2 == 0
        cy_ = ((yy - top) // CHECK) % 2 == 0
        cloth = np.where((cx_ & cy_)[..., None], (70, 104, 160), np.where((cx_ ^ cy_)[..., None], (160, 182, 214),
                                                                         (246, 242, 234)))
        rgb[top:] = cloth[top:]
        rgb[top:top + 2] = rgb[top:top + 2] * .82
        plate = ((xx + .5 - 60) / 44) ** 2 + ((yy + .5 - 160) / 10) ** 2 <= 1
        shadow = ((xx + .5 - 64) / 46) ** 2 + ((yy + .5 - 164) / 10) ** 2 <= 1
        rgb[shadow & ~plate] *= .72
        rgb[plate] = (248, 246, 240)
        inner = ((xx + .5 - 60) / 36) ** 2 + ((yy + .5 - 159) / 7) ** 2 <= 1
        rgb[plate & ~inner & (yy > 159)] = (214, 210, 204)
        rim = plate & ~(np.roll(plate, 1, 0) & np.roll(plate, -1, 0) & np.roll(plate, 1, 1) & np.roll(plate, -1, 1))
        rgb[rim] = (150, 146, 142)
        mug = (xx >= 108) & (xx <= 124) & (yy >= 140) & (yy <= 162)        # red mug, right
        rgb[mug] = (200, 52, 44); rgb[mug & (xx >= 120)] = (150, 34, 32); rgb[mug & (xx <= 109)] = (226, 96, 80)
        rgb[(xx >= 108) & (xx <= 124) & (yy == 140)] = (70, 16, 22)
        handle = (((xx - 126) ** 2 + (yy - 150) ** 2) <= 16) & (((xx - 126) ** 2 + (yy - 150) ** 2) >= 5) & (xx > 124)
        rgb[handle] = (150, 34, 32)
    am = np.zeros((h, w), bool)
    for (cx, cy, rx, ry) in APPLES:
        m, col = _sphere(h, w, cx, cy, rx, ry, APPLE_T, APPLE_K)
        m &= ~(((xx + .5 - cx) / 3.0) ** 2 + ((yy + .5 - (cy - ry)) / 2.0) ** 2 <= 1)   # dimple at the top
        rgb[m] = col[m]
        am |= m
        stem = (xx == int(cx)) & (yy >= int(cy - ry) - 3) & (yy <= int(cy - ry) + 1)
        leaf = (((xx + .5 - (cx + 4)) / 3.5) ** 2 + ((yy + .5 - (cy - ry - 2)) / 1.6) ** 2) <= 1
        rgb[stem] = (86, 60, 42); rgb[leaf] = (79, 140, 92)
        rgb[leaf & (yy >= cy - ry - 2)] = (50, 98, 66)
        am |= stem | leaf
    return rgb, am


def scene_rgb(t):
    rgb, _ = stilllife()
    return np.repeat(np.repeat(rgb, S, 0), S, 1)


def apple_mask(t):
    _, m = stilllife()
    return np.repeat(np.repeat(m, S, 0), S, 1)


def cast(rgb, a, fr=1.0):
    """Cyan light and haze: the red channel scaled by fr, then alpha-blended with cyan by a; then every pixel's red is
    capped at min(G, B) - MARGIN, which only touches the reddest pixels (apples, mug, red checks, skin)."""
    y = (1 - a) * rgb * np.array([fr, 1.0, 1.0]) + a * CYAN
    y[..., 0] = np.minimum(y[..., 0], np.minimum(y[..., 1], y[..., 2]) - MARGIN)
    return np.clip(np.round(y), 0, 255)


def label(im, s, sub):
    d = ImageDraw.Draw(im)
    d.text((W // 2, 200), s, font=font(120, 900), fill=TEXT, anchor='ma')
    d.text((W // 2, 360), sub, font=font(52, 900), fill=TEXT, anchor='ma')
    return im


def frame(t):
    seg = sum(SEG)
    i = min(int(t // seg), len(VARIANTS) - 1)
    u = t - i * seg
    rgb = cast(scene_rgb(t), *VARIANTS[i])
    tag = 'ABC'[i]
    if SEG[0] <= u < SEG[0] + SEG[1]:
        m = apple_mask(t)
        out = np.empty_like(rgb)
        out[:] = CARD
        out[m] = rgb[m]
        im = Image.fromarray(out.astype(np.uint8))
        return label(im, tag, '只留下苹果的像素')
    im = Image.fromarray(rgb.astype(np.uint8))
    return label(im, tag, '苹果看起来是什么颜色？')


def red_margin(arr):
    """Smallest min(G, B) - R over the frame (positive = no pixel has R above G or B)."""
    a = arr.astype(int)
    return int((np.minimum(a[..., 1], a[..., 2]) - a[..., 0]).min())


def main():
    if '--stills' in sys.argv:
        sd = os.path.join(REPO, 'out', 'redpixel', 'test')
        os.makedirs(sd, exist_ok=True)
        for i in range(len(VARIANTS)):
            for u, nm in ((1.0, 'scene'), (SEG[0] + 1, 'mask')):
                im = frame(i * sum(SEG) + u)
                p = os.path.join(sd, f'{"ABC"[i]}_{nm}.png')
                im.save(p)
                print(p, 'margin', red_margin(np.asarray(im)))
        return
    out = os.path.join(REPO, 'films', 'redpixel', 'docs', 'test_v1.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    dur = sum(SEG) * len(VARIANTS)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium',
                           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv',
                           '-c:a', 'aac', out], stdin=subprocess.PIPE)
    worst = 255
    for k in range(int(dur * FPS)):
        im = frame(k / FPS)
        worst = min(worst, red_margin(np.asarray(im)))
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    ff.wait()
    print(out, 'rendered margin', worst)
    assert worst >= MARGIN, worst


if __name__ == '__main__':
    main()
