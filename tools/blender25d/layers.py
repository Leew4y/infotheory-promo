"""Cut the changeblind office into flat pixel layers for a 2.5D test in Blender (tools/blender25d/scene.py).

    ~/envs/research/bin/python tools/blender25d/layers.py      -> out/blender25d/layers/*.png + layers.json

Each layer is the art at 1 px per art cell (RGBA, empty cells transparent), cropped to its box; layers.json gives each
box in art cells (x0, y0 top-left, w, h) so scene.py can place it. Art rows are those of office.py before its DY shift:
the skirting's top is row 160 (FLOOR), the floor starts at row 163.
The wall layer has the window's glass left transparent, so a sky plane behind the wall shows through it and the sun
can shine in.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'changeblind'))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import office  # noqa: E402
from px import Canvas  # noqa: E402

OUT = os.path.join(office.REPO, 'out', 'blender25d', 'layers')
FLOOR = office.FLOOR  # 160

# boxes in art cells: x0, y0, x1, y1 inclusive
PLANT = (4, 124, 26, 162)
SHELF = (84, 96, 132, 127)
WINDOW_GLASS = (11, 73, 47, 105)


def crop(c, box):
    x0, y0, x1, y1 = box
    out = Canvas(x1 - x0 + 1, y1 - y0 + 1)
    out.g = c.g[y0:y1 + 1, x0:x1 + 1].copy()
    return out


def clear(c, box):
    x0, y0, x1, y1 = box
    c.g[y0:y1 + 1, x0:x1 + 1] = None


def save(name, c, x0, y0, layers):
    c.image(scale=1).save(os.path.join(OUT, f'{name}.png'))
    layers[name] = {'x0': int(x0), 'y0': int(y0), 'w': int(c.w), 'h': int(c.h)}


def main():
    os.makedirs(OUT, exist_ok=True)
    layers = {}
    st = office.STATIC.copy()
    save('plant', crop(st, PLANT), PLANT[0], PLANT[1], layers)
    save('shelf', crop(st, SHELF), SHELF[0], SHELF[1], layers)

    # wall: the wall colour where the art is empty, the skirting, the window with its glass cut out, the clock
    wall = st.copy()
    clear(wall, PLANT)
    clear(wall, SHELF)
    wall.g[FLOOR + 3:, :] = None
    x0, y0, x1, y1 = WINDOW_GLASS
    glass = wall.g[y0:y1 + 1, x0:x1 + 1]
    glass[(glass == 'M') | (glass == 'm')] = None
    # clock hands at ten past twelve, as office.py draws them at rest
    import math
    cx, cy = 102, 80
    for q in range(0, 6):
        wall.px(round(cx + q * math.sin(math.pi / 3)), round(cy - q * math.cos(math.pi / 3)), 'K')
    for q in range(0, 4):
        wall.px(cx, cy - q, 'K')
    for q in range(0, 9):
        wall.px(cx, cy - q, 'R')
    wall.px(cx, cy, 'K')
    top = 40
    w = crop(wall, (0, top, office.AW - 1, FLOOR + 2))
    filled = w.g != None  # noqa: E711
    w.g[:FLOOR - top, :][~filled[:FLOOR - top, :]] = 'C'
    w.g[FLOOR - top:, :][~filled[FLOOR - top:, :]] = 'c'
    # the glass cells stay empty: undo the fill there
    gy0, gy1 = y0 - top, y1 - top
    sub = wall.g[y0:y1 + 1, x0:x1 + 1]
    w.g[gy0:gy1 + 1, x0:x1 + 1][sub == None] = None  # noqa: E711
    save('wall', w, 0, top, layers)

    # the 核算员 (feet at row 148 in office.py, behind the desk) and the desk with what is on it
    acc = office.ACC
    save('acc', acc, 76 - acc.w // 2, 148 - acc.h, layers)
    desk = office.DESK
    ys = [y for y in range(desk.h) if any(v is not None for v in desk.g[y])]
    xs = [x for x in range(desk.w) if any(v is not None for v in desk.g[:, x])]
    d = crop(desk, (min(xs), min(ys), max(xs), max(ys)))
    # two red stamp marks on the top sheet
    for i in range(2):
        d.rect(93 + i * 3 - min(xs), 132 - min(ys), 94 + i * 3 - min(xs), 133 - min(ys), 'R')
    save('desk', d, min(xs), min(ys), layers)

    # floor tile: one 46 x 16 cell repeat of the planks (two rows of 8, the second offset by 23)
    f = Canvas(46, 16, 'T')
    for y in (7, 15):
        f.hline(0, 45, y, 't')
    f.vline(0, 0, 6, 't')
    f.vline(23, 8, 14, 't')
    save('floor_tile', f, 0, 0, layers)

    # sky behind the window: light at the top, deeper below, two clouds
    s = Canvas(64, 48, 'M')
    s.rect(0, 30, 63, 47, 'm')
    for (cx0, cy0, w0) in ((8, 12, 14), (36, 20, 18)):
        s.rect(cx0, cy0, cx0 + w0, cy0 + 2, 'D')
        s.rect(cx0 + 3, cy0 - 2, cx0 + w0 - 4, cy0 - 1, 'D')
        s.hline(cx0 + 1, cx0 + w0 - 1, cy0 + 3, 'd')
    save('sky', s, 0, 0, layers)

    with open(os.path.join(OUT, 'layers.json'), 'w') as fh:
        json.dump({'floor_row': FLOOR + 3, 'art_w': office.AW, 'layers': layers}, fh, indent=1)
    for k, v in layers.items():
        print(k, v)


if __name__ == '__main__':
    main()
