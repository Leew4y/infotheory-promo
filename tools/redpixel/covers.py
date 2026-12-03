"""Covers for 《这张图里没有一个红色像素》 (redpixel): the film's still life under the same cast (variant as film.py),
with the title in the film's band. The 3:4 cover is cut from the page; the 4:3 one is the still life widened by
continuing the wall and the gingham cloth to both sides (nothing else is added).

    ~/envs/research/bin/python tools/redpixel/covers.py  -> films/redpixel/delivery/cover_3x4.jpg (1080x1440),
                                                             cover_4x3.jpg (1440x1080)
Saved as JPEG 4:4:4 at quality 95, then decoded and checked like the film: every pixel R <= min(G, B).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film as F  # noqa: E402

OUT = os.path.join(F.REPO, 'films', 'redpixel', 'delivery')
S = F.S


def title(im, y0, size1, size2, gap, pad=36):
    """The film's band with the title, at the top of im."""
    W = im.width
    h = size1 + gap + size2 + 2 * pad - 10
    d = ImageDraw.Draw(im)
    x0, x1 = 36, W - 36
    d.rectangle((x0, y0, x1, y0 + h), fill=F.BAND_EDGE)
    d.rectangle((x0 + 8, y0 + 8, x1 - 8, y0 + h - 8), fill=F.BAND)
    d.text((W // 2, y0 + pad), '这张图里', font=F.font(size1), fill=F.INK, anchor='ma')
    d.text((W // 2, y0 + pad + gap), '没有一个红色像素', font=F.font(size2), fill=F.INK_ACC, anchor='ma')
    return im


def wide_art(r0, r1, aw=180):
    """Rows r0..r1 of the cast still life, widened to aw art columns: wall rows continue in the wall colour, cloth rows
    (150 and below) continue the gingham (period 12)."""
    art = F.ART['deadpan']
    pad = (aw - art.shape[1]) // 2
    out = np.empty((r1 - r0, aw, 3), np.uint8)
    wall = art[2, 2]
    for j in range(aw):
        x = j - pad
        if 0 <= x < art.shape[1]:
            out[:, j] = art[r0:r1, x]
        else:
            src = art[r0:r1, x % 12].copy()
            src[np.arange(r0, r1) < 150] = wall
            out[:, j] = src
    return out


def red_ok(path):
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    return int((np.minimum(a[..., 1], a[..., 2]) - a[..., 0]).min())


def main():
    os.makedirs(OUT, exist_ok=True)
    a = Image.fromarray(F.page(F.ART['deadpan'])).crop((0, 32 * S, 1080, 32 * S + 1440))
    title(a, 40, 96, 104, 124)
    b = Image.fromarray(F.page(wide_art(36, 171)))
    title(b, 30, 88, 96, 112)
    for im, nm in ((a, 'cover_3x4.jpg'), (b, 'cover_4x3.jpg')):
        p = os.path.join(OUT, nm)
        assert F.TC.red_margin(np.asarray(im)) >= F.SAFE
        im.save(p, quality=95, subsampling=0)
        m = red_ok(p)
        print(p, im.size, f'decoded JPEG red margin {m}')
        assert m >= 0, (p, m)


if __name__ == '__main__':
    main()
