"""Covers for 《有样东西一直在变，你发现了吗》: 3:4 (1080x1440) and 4:3 (1440x1080), from the office as the film starts
(cream wall: a cover must not give the answer away) and the title in two lines.

    ~/envs/research/bin/python tools/changeblind/covers.py  -> films/changeblind/delivery/cover_3x4.jpg, cover_4x3.jpg
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import office  # noqa: E402

OUT = os.path.join(office.REPO, 'films', 'changeblind', 'delivery')
INK, RED, WALL = office.INK, office.RED, office.WALL0


def title(d, xy, size, anchor):
    x, y = xy
    d.text((x, y), '有样东西一直在变', font=office.font(size, 900), fill=INK, anchor=anchor)
    d.text((x, y + size + 26), '你发现了吗？', font=office.font(size, 900), fill=RED, anchor=anchor)


def main():
    os.makedirs(OUT, exist_ok=True)
    page, _ = office.page(0.0, WALL)          # the office at the start; the art spans x 0-1080
    room = page.crop((0, 520, 1080, 1560))     # window, clock, shelf, desk, her, a strip of floor
    # 3:4: title on top, the room below
    a = Image.new('RGBA', (1080, 1440), WALL + (255,))
    a.alpha_composite(room.resize((1080, 1040), Image.NEAREST), (0, 400))
    title(ImageDraw.Draw(a), (540, 110), 104, 'ma')
    a.convert('RGB').save(os.path.join(OUT, 'cover_3x4.jpg'), quality=92)
    # 4:3: the title in three lines on the left, the room smaller on the right
    b = Image.new('RGBA', (1440, 1080), WALL + (255,))
    r = room.resize((884, 851), Image.NEAREST)
    b.alpha_composite(r, (1440 - 884, 1080 - 851))
    k = 851 / 1040
    sk = round(((office.FLOOR + office.DY) * office.S - 520) * k)            # the skirting's top in r
    fl = round(((office.FLOOR + 3 + office.DY) * office.S - 520) * k)        # the floor's top in r (below pot and desk)
    y0 = 1080 - 851
    ImageDraw.Draw(b).rectangle([0, y0 + sk, 1440 - 884, y0 + fl], fill=office.SKIRT0)
    b.alpha_composite(r.crop((0, fl, 1440 - 884, 851)), (0, y0 + fl))      # floor only, carried left
    d = ImageDraw.Draw(b)
    for i, (s, col) in enumerate((('有样东西', INK), ('一直在变', INK), ('你发现了吗？', RED))):
        d.text((64, 290 + i * 118), s, font=office.font(86, 900), fill=col, anchor='la')
    b.convert('RGB').save(os.path.join(OUT, 'cover_4x3.jpg'), quality=92)
    print(OUT)


if __name__ == '__main__':
    main()
