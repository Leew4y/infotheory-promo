"""Covers for 《他从你眼前消失了》: 3:4 (1080x1440) and 4:3 (1440x1080), from the film's own pieces: the wall, the "+",
核算员 drawn larger than in the test (a cover is a thumbnail, not a test), and the title in two lines.

    ~/envs/research/bin/python tools/blindspot/covers.py  -> films/blindspot/delivery/cover_3x4.jpg, cover_4x3.jpg
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from film import REPO, PAL, INK, RED, WALL, WALL_D, WOOD, WOOD_D, GREY, accountant_spr, font  # noqa: E402

OUT = os.path.join(REPO, 'films', 'blindspot', 'delivery')


def cover(w, h, floor_y, cross_xy, fig_cx, s, title_xy, size, anchor):
    im = Image.new('RGBA', (w, h), WALL + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, floor_y, w, floor_y + 23], fill=WALL_D)
    d.rectangle([0, floor_y + 24, w, h], fill=WOOD)
    for y in range(floor_y + 24 + 66, h, 66):
        d.rectangle([0, y, w, y + 5], fill=WOOD_D)
    x, y = cross_xy
    d.rectangle([x - 48, y - 9, x + 48, y + 9], fill=INK)
    d.rectangle([x - 9, y - 48, x + 9, y + 48], fill=INK)
    img = accountant_spr().image(scale=s)
    # 核算员, half faded: he is disappearing
    faded = img.copy()
    alpha = faded.getchannel('A').point(lambda a: int(a * 0.55))
    faded.putalpha(alpha)
    im.alpha_composite(faded, (int(fig_cx - img.width / 2), floor_y - img.height))
    tx, ty = title_xy
    d.text((tx, ty), '闭上左眼，', font=font(size), fill=INK, anchor=anchor)
    d.text((tx, ty + size + 24), '他就不见了', font=font(size), fill=RED, anchor=anchor)
    return im.convert('RGB')


def main():
    os.makedirs(OUT, exist_ok=True)
    a = cover(1080, 1440, 1060, (200, 860), 800, 9, (540, 230), 120, 'ma')
    a.save(os.path.join(OUT, 'cover_3x4.jpg'), quality=92)
    b = cover(1440, 1080, 860, (200, 640), 1180, 8, (80, 170), 118, 'la')
    b.save(os.path.join(OUT, 'cover_4x3.jpg'), quality=92)
    print(OUT)


if __name__ == '__main__':
    main()
