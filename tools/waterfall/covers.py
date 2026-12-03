"""Covers for 《盯住它 20 秒，停下的瀑布会往上爬》: the film's set at its first frame (3:4, cropped from the page) and
the same set drawn wider (4:3), with the title.

    ~/envs/research/bin/python tools/waterfall/covers.py  -> films/waterfall/delivery/cover_3x4.jpg (1080x1440), cover_4x3.jpg (1440x1080)
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
from timeline import ADAPT_S  # noqa: E402
import scene  # noqa: E402

OUT = os.path.join(film.REPO, 'films', 'waterfall', 'delivery')


def title(im, x, y0, s1, s2, gap):
    d = ImageDraw.Draw(im)
    d.text((x, y0), f'盯住它 {ADAPT_S} 秒', font=film.font(s1), fill=film.WHITE, anchor='ma', stroke_width=s1 // 8, stroke_fill=film.INK)
    d.text((x, y0 + gap), '停下的瀑布会往上爬', font=film.font(s2), fill=film.GOLD, anchor='ma', stroke_width=s2 // 7,
           stroke_fill=film.INK)
    return im


def page(aw, ah, wx, wy, foot):
    S = scene.S
    bg = scene.scenery(aw, ah, wx, wy, foot=foot)
    vig = scene.vignette(aw * S, ah * S)
    tile = film._TILE[:, :(wx[1] - wx[0]) * S]
    bg[wy[0] * S:wy[1] * S, wx[0] * S:wx[1] * S] = tile[:(wy[1] - wy[0]) * S]
    im = Image.fromarray((bg * vig).astype(np.uint8)).convert('RGBA')
    im.alpha_composite(scene.front(aw, ah, wx, wy))
    im.alpha_composite(film.accountant_layer('deadpan', False, aw, ah, foot))
    d = ImageDraw.Draw(im)
    x, y = (wx[0] + wx[1]) * S // 2, round((wy[0] + wy[1]) * S * .5)
    for w, col in ((14, film.INK), (8, (230, 40, 40))):
        d.rectangle((x - 30 - w // 2 + 4, y - w // 2, x + 30 + w // 2 - 4, y + w // 2), fill=col)
        d.rectangle((x - w // 2, y - 30 - w // 2 + 4, x + w // 2, y + 30 + w // 2 - 4), fill=col)
    return im.convert('RGB')


def main():
    os.makedirs(OUT, exist_ok=True)
    a = page(180, 320, (40, 140), (70, 260), film.FOOT).crop((0, 120, 1080, 1560))
    title(a, 540, 22, 96, 108, 118).save(os.path.join(OUT, 'cover_3x4.jpg'), quality=92)
    b = page(240, 180, (110, 190), (54, 150), (62, 138))
    title(b, 720, 26, 92, 104, 116).save(os.path.join(OUT, 'cover_4x3.jpg'), quality=92)
    print(os.path.join(OUT, 'cover_3x4.jpg'), os.path.join(OUT, 'cover_4x3.jpg'))


if __name__ == '__main__':
    main()
