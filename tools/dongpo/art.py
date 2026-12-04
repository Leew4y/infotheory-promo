"""Shared art and clock for the 《东坡三十串钱》 route samples (one shot, three routes; a study, not the film).

Su Shi at Huangzhou (《答秦太虚书》, read on zh.wikisource): on the first of each month he took 4500 coins, cut them into
thirty strings and hung them on the roof beam; at dawn he lifted one down with a picture fork. The shot: dawn, his room;
the view rises from the desk to the beam with the thirty strings.

The set is one tall art canvas, AW x AH cells (8 page px per cell in the flat route), split into layers so the Blender
routes can stand them at depths. Rows count from the top; FLOOR is the first floor row. pose(t) is the one clock all
three routes use. Everything is pure: no randomness, no wall clock.

    ~/envs/research/bin/python tools/dongpo/art.py   -> out/dongpo/layers/*.png + layers.json (for Blender)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
from px import PAL, Canvas, chibi, trim  # noqa: E402,F401

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(REPO, 'out', 'dongpo')
W, H, FPS, S = 1080, 1920, 30, 8
AW, AH = 135, 330                 # the tall canvas; the page shows 240 rows of it
VIEW = 240
FLOOR = 300                       # first floor row
ROOF = 44                         # first wall row under the roof band
BEAM0, BEAM1 = 58, 67             # the beam's rows
N_STRINGS, PITCH, SX0 = 30, 4, 8  # thirty strings, one every 4 cells, the first at x = 8
STR0, STR1 = 68, 88               # a string: cord from the beam, the coins, a knot
DUR = 3.0
PAN = AH - VIEW                   # 90 rows from the desk view (top row 90) to the beam view (top row 0)


# ---------------------------------------------------------------- the clock

def ease01(t):
    """0 -> 1: hold on the desk to 0.4 s, rise to 2.5 s (smoothstep), hold on the beam to the end."""
    k = min(1.0, max(0.0, (t - 0.4) / 2.1))
    return k * k * (3 - 2 * k)


def view_top(t):
    """First canvas row in view, in cells (a float; the pixel routes round it)."""
    return PAN * (1.0 - ease01(t))


# ---------------------------------------------------------------- layers

def wall():
    c = Canvas(AW, AH)
    # roof band: the dark underside, rafters running away (vertical strips), the wall plate along the top of the wall
    c.rect(0, 0, AW - 1, ROOF - 9, 't')
    for x in range(2, AW, 9):
        c.rect(x, 0, x + 4, ROOF - 12, 'T'); c.vline(x + 4, 0, ROOF - 12, 'K')
        c.rect(x, ROOF - 11, x + 4, ROOF - 10, 'K')
    c.rect(0, ROOF - 8, AW - 1, ROOF - 1, 'T'); c.hline(0, AW - 1, ROOF - 8, 'y'); c.hline(0, AW - 1, ROOF - 1, 'K')
    # plaster wall
    c.rect(0, ROOF, AW - 1, FLOOR - 4, 'C')
    c.rect(0, FLOOR - 3, AW - 1, FLOOR - 1, 'c'); c.hline(0, AW - 1, FLOOR - 3, 'K')
    # paper window (left): dark frame, warm paper lit from outside at dawn, a lattice
    x0, y0, x1, y1 = 14, 128, 54, 190
    c.rect(x0, y0, x1, y1, 'K'); c.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, 't')
    c.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, 'Y')
    c.rect(x0 + 3, y0 + 3, x1 - 3, y0 + 14, 'W')
    for x in range(x0 + 3 + 6, x1 - 3, 7):
        c.vline(x, y0 + 3, y1 - 3, 'T')
    for y in range(y0 + 3 + 7, y1 - 3, 8):
        c.hline(x0 + 3, x1 - 3, y, 'T')
    c.rect(x0 - 2, y1 + 1, x1 + 2, y1 + 2, 'T'); c.hline(x0 - 2, x1 + 2, y1 + 3, 'K')
    # hanging scroll (right): paper on a dark mount, three columns of brush marks
    sx0, sy0, sx1, sy1 = 90, 118, 114, 196
    c.rect(sx0 - 1, sy0 - 3, sx1 + 1, sy0 - 2, 't'); c.vline((sx0 + sx1) // 2, sy0 - 8, sy0 - 4, 'K')
    c.rect(sx0, sy0, sx1, sy1, 'K'); c.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, 'w')
    c.rect(sx0 + 3, sy0 + 3, sx1 - 3, sy1 - 3, 'W')
    for i, cx in enumerate((sx1 - 6, (sx0 + sx1) // 2, sx0 + 6)):
        for j, y in enumerate(range(sy0 + 7, sy1 - 8 - i * 9, 4)):
            c.hline(cx - 1 + (j % 2), cx + (j % 3 == 0), y, 'K')
    c.rect(sx0 + 4, sy1 - 9, sx0 + 7, sy1 - 6, 'R')          # the seal
    c.rect(sx0 - 2, sy1 + 1, sx1 + 2, sy1 + 2, 't')
    return c


def string_sprite():
    """One string of coins, 2 x (STR1 - STR0 + 1) cells: the cord, the coins edge-on (a line every third row), the
    knot. Two cells wide on a pitch of four, so the gaps between the thirty strings stay open."""
    h = STR1 - STR0 + 1
    c = Canvas(2, h)
    c.rect(0, 0, 0, 3, 't')
    for y in range(4, h - 3):
        c.px(0, y, 'O'); c.px(1, y, 'o')
        if (y - 4) % 3 == 2:
            c.px(0, y, 'o'); c.px(1, y, 't')
    c.px(0, 4, 'y')
    c.rect(0, h - 3, 0, h - 1, 't'); c.px(1, h - 1, 't')
    return c


STRING = string_sprite()


def string_xs():
    return [SX0 + PITCH * i for i in range(N_STRINGS)]


def beam(with_strings=True):
    c = Canvas(AW, AH)
    # two posts at the sides, up to the wall plate
    for x0 in (0, AW - 6):
        c.rect(x0, ROOF, x0 + 5, FLOOR - 1, 'T'); c.vline(x0 + (5 if x0 == 0 else 0), ROOF, FLOOR - 1, 'K')
        c.vline(x0 + (1 if x0 == 0 else 4), ROOF, FLOOR - 1, 'y')
    # the beam: highlight on top, grain, dark underside
    c.rect(0, BEAM0, AW - 1, BEAM1, 'T')
    c.hline(0, AW - 1, BEAM0, 'y'); c.hline(0, AW - 1, BEAM0 - 1, 'K'); c.hline(0, AW - 1, BEAM1, 't')
    c.hline(0, AW - 1, BEAM1 + 1, 'K')
    for i, x in enumerate(range(5, AW - 8, 13)):
        y = BEAM0 + 3 + (i % 3) * 2
        c.hline(x, x + 6 + (i % 2) * 3, y, 't')
    if with_strings:
        for x in string_xs():
            c.blit(STRING, x, STR0)
    return c


def man():
    """Su Shi seated behind the desk: a Q-version figure in a pale robe and a tall square scholar's cap; cut off at
    the desk top (he sits, so nothing shows under the desk)."""
    p = chibi('short', 'H', 'W', 'W', face='neutral')
    c = Canvas(p.w, p.h + 7)
    c.blit(p, 0, 7)
    g = c.g
    rows = [y for y in range(c.h) if any(v is not None for v in g[y])]
    top = rows[0]
    xs = [x for x in range(c.w) if g[top + 2, x] is not None]
    hx0, hx1 = min(xs), max(xs)
    # the cap: a tall square crown, a little narrower than the head, with a fold line and two short ties at the back
    c.rect(hx0 + 2, top - 7, hx1 - 2, top + 3, 'K')
    c.rect(hx0 + 3, top - 6, hx1 - 3, top + 2, 'H')
    c.vline((hx0 + hx1) // 2, top - 6, top + 2, 'h')
    c.px(hx0 + 1, top + 3, 'K'); c.px(hx1 - 1, top + 3, 'K')
    out = trim(c)
    cut = out.h - 5                       # keep the head, the cap and the chest; the desk top covers the rest
    keep = Canvas(out.w, cut)
    keep.g = out.g[:cut].copy()
    return keep


MAN = man()
MAN_X = 68 - MAN.w // 2
MAN_Y = 247 - MAN.h + 2           # his chest behind the desk top


def desk():
    c = Canvas(AW, AH)
    top = 248
    c.rect(20, top, 115, top + 3, 'T'); c.hline(20, 115, top, 'y'); c.hline(20, 115, top + 3, 't')
    c.hline(19, 116, top - 1, 'K'); c.vline(19, top, top + 3, 'K'); c.vline(116, top, top + 3, 'K')
    c.rect(22, top + 4, 113, top + 8, 't'); c.hline(22, 113, top + 9, 'K')
    for x0 in (24, 108):
        c.rect(x0, top + 9, x0 + 3, FLOOR + 6, 't'); c.vline(x0 + 4, top + 9, FLOOR + 6, 'K')
    # inkstone with ink
    c.rect(28, top - 4, 40, top - 1, 'K'); c.rect(29, top - 3, 39, top - 1, 'X'); c.rect(31, top - 3, 34, top - 2, 'K')
    # thread-bound books
    for i, (y, k) in enumerate(((top - 3, 'B'), (top - 6, 'b'), (top - 9, 'B'))):
        x0 = 44 + (i % 2)
        c.rect(x0, y, x0 + 14, y + 2, 'K'); c.rect(x0 + 1, y, x0 + 13, y + 1, k); c.hline(x0 + 1, x0 + 13, y + 2, 'W')
    # brush pot with brushes
    c.rect(94, top - 12, 101, top - 1, 'K'); c.rect(95, top - 11, 100, top - 1, 'T'); c.vline(99, top - 11, top - 1, 't')
    for x, h in ((95, 8), (97, 11), (99, 7)):
        c.vline(x, top - 12 - h, top - 12, 't'); c.px(x, top - 12 - h, 'K')
    # an unlit oil lamp
    c.rect(106, top - 7, 110, top - 1, 'K'); c.rect(107, top - 6, 109, top - 1, 'o'); c.px(108, top - 8, 'K')
    return c


def floor():
    c = Canvas(AW, AH)
    c.rect(0, FLOOR, AW - 1, AH - 1, 'T')
    for y in range(FLOOR + 7, AH, 7):
        c.hline(0, AW - 1, y, 't')
    for i, y in enumerate(range(FLOOR, AH, 7)):
        for x in range((i * 19) % 38 - 38, AW, 38):
            c.vline(x, y, y + 6, 't')
    return c


def layers():
    """Back to front."""
    m = Canvas(AW, AH)
    m.blit(MAN, MAN_X, MAN_Y)
    return {'wall': wall(), 'floor': floor(), 'beam': beam(), 'man': m, 'desk': desk()}


def composite():
    c = Canvas(AW, AH)
    for lay in layers().values():
        c.blit(lay, 0, 0)
    return c


def rgba(c):
    """Canvas -> H x W x 4 uint8 (transparent where empty)."""
    return np.asarray(c.image(scale=1))


def main():
    from PIL import Image
    d = os.path.join(OUT, 'layers')
    os.makedirs(d, exist_ok=True)
    meta = {'aw': AW, 'ah': AH, 'floor': FLOOR, 'roof': ROOF, 'beam': [BEAM0, BEAM1], 'strings': string_xs(),
            'str': [STR0, STR1], 'man': [int(v) for v in (MAN_X, MAN_Y, MAN.w, MAN.h)], 'layers': {}}
    for name, lay in layers().items():
        Image.fromarray(rgba(lay), 'RGBA').save(os.path.join(d, f'{name}.png'))
        meta['layers'][name] = name + '.png'
    Image.fromarray(rgba(beam(with_strings=False)), 'RGBA').save(os.path.join(d, 'beam_bare.png'))
    Image.fromarray(rgba(STRING), 'RGBA').save(os.path.join(d, 'string.png'))
    Image.fromarray(rgba(composite()), 'RGBA').save(os.path.join(d, 'composite.png'))
    json.dump(meta, open(os.path.join(d, 'layers.json'), 'w'), indent=1)
    print(d)


if __name__ == '__main__':
    main()
