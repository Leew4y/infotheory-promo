"""The waterfall set for 《盯住它 30 秒，停下的瀑布会往上爬》: everything but the falling water, which is
test_clip.py's texture, pasted into the gap left for it.

Drawn on an art grid (S = 6 page px per cell) with a fixed seed, so it is the same in every frame: a dithered sky with
two clouds, two layers of far hills, pines and round trees on the cliff tops, rock walls built from outlined boulders
(lit from the upper left, wetter and darker next to the water, darker lower down), moss and hanging vines, the river's
lip, a ledge for the 核算员 with her shadow, the pool with the fall's reflection and a few stones. In front of the
water, also static: wet boulders stacked down its edges (narrowing it at the lip), the lip, the foam cloud and a faint
mist at its foot (front()). A soft vignette is applied over the page, the same in every
frame.

    scenery(aw, ah, wx, wy) -> page-px RGB array; front(aw, ah, wx, wy) -> page-px RGBA image; vignette(w, h) -> array
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

S = 6
INK = (29, 26, 36)
OUTLINE = (44, 38, 42)
ROCK = [(92, 82, 80), (110, 98, 92), (128, 116, 104), (100, 94, 98)]
SKY = [(78, 126, 190), (104, 154, 210), (142, 186, 226), (190, 216, 236)]
LEAF, LEAF_D, LEAF_L, BARK = (79, 140, 92), (44, 92, 62), (126, 180, 104), (96, 66, 48)


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


def _dither_bands(img, y0, y1, cols):
    """A vertical gradient through the colours, ordered-dithered (4 x 4 Bayer) between neighbours: the pixel-art way
    to shade a sky without banding."""
    n = len(cols)
    xs = np.arange(img.shape[1])
    for y in range(y0, y1):
        pos = (y - y0) / max(1, y1 - y0 - 1) * (n - 1)
        i = min(int(pos), n - 2)
        f = pos - i
        hi = f > BAYER[y % 4, xs % 4]
        img[y] = cols[i]
        img[y, hi] = cols[i + 1]


def _cloud(img, cx, cy, r):
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    m = np.zeros(img.shape[:2], bool)
    for dx, dy, rr in ((0, 0, r), (-r * .9, r * .25, r * .7), (r * .9, r * .3, r * .65), (r * .35, -r * .45, r * .6)):
        m |= ((xx - cx - dx) / 1.6) ** 2 + (yy - cy - dy) ** 2 <= rr ** 2
    m &= yy <= cy + r * .55
    img[m] = (236, 242, 248)
    shade = m & ~np.roll(m, -2, 0)
    img[shade] = (204, 218, 232)


def _hills(img, top, rng):
    aw = img.shape[1]
    for base, amp, col, sm in ((top - 8, 9, (150, 180, 204), 9), (top - 5, 6, (110, 146, 168), 5)):
        h = gaussian_filter(rng.standard_normal(aw), sm, mode='wrap')
        h = base - (h - h.min()) / (np.ptp(h) + 1e-9) * amp
        for x in range(aw):
            img[int(h[x]):top, x] = col


def _pine(img, x, y, h):
    for r in range(h):
        w = 1 + (r * 4) // h + (r % 3 == 2)
        img[y - h + r, max(0, x - w):x + w + 1] = LEAF_D if r % 3 == 2 else LEAF
        if r % 3 == 0:
            img[y - h + r, max(0, x - w):x] = LEAF_L
    img[y - h - 1, x] = LEAF_D
    img[y:y + 2, x] = BARK


def _round_tree(img, x, y, r):
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    m = (xx - x) ** 2 + (yy - (y - r - 2)) ** 2 <= r * r
    img[m] = LEAF
    img[m & ((xx - x + r / 2) ** 2 + (yy - (y - r - 2) + r / 2) ** 2 <= (r / 2) ** 2)] = LEAF_L
    img[m & ~np.roll(m, -1, 0)] = LEAF_D
    img[y - 2:y + 1, x] = BARK


def _rocks(aw, ah, top, bot, wx, rng):
    """Outlined boulders on both walls (Voronoi cells, wider than tall), lit from the upper left."""
    n = 110
    pts = np.c_[rng.uniform(0, aw, n), rng.uniform(top - 6, bot + 6, n)]
    yy, xx = np.mgrid[0:ah, 0:aw]
    d = (xx[..., None] - pts[:, 0]) ** 2 + ((yy[..., None] - pts[:, 1]) * 1.35) ** 2
    idx = d.argmin(-1)
    base = np.array(ROCK)[rng.integers(0, len(ROCK), n)][idx].astype(float)
    out = base.copy()
    up, left = np.roll(idx, 1, 0) != idx, np.roll(idx, 1, 1) != idx
    down, right = np.roll(idx, -1, 0) != idx, np.roll(idx, -1, 1) != idx
    down2 = np.roll(idx, -2, 0) != idx
    out[(up | left)] = base[(up | left)] + 30
    out[down2 & ~down] = base[down2 & ~down] - 22
    speck = gaussian_filter(rng.standard_normal((ah, aw)), .7) > 1.25
    out[speck] -= 18
    out[down | right] = OUTLINE
    # darker with depth, wetter (blue-grey, darker) next to the water
    k = np.clip((yy - top) / (bot - top), 0, 1)
    out *= (1 - .28 * k)[..., None]
    dist = np.minimum(np.abs(xx - (wx[0] - 1)), np.abs(xx - wx[1]))
    wet = np.clip(1 - dist / 9, 0, 1)[..., None]
    out = out * (1 - .35 * wet) + np.array((40, 62, 84)) * .35 * wet
    # moss on the lit tops of boulders in the upper half
    moss = up & ~(down | right) & (yy < top + (bot - top) * .55) & (gaussian_filter(rng.standard_normal((ah, aw)), 1.5) > .2)
    out[moss] = LEAF
    out[moss & (np.roll(moss, 1, 1))] = LEAF_D
    return np.clip(out, 0, 255).astype(np.uint8)


def scenery(aw=180, ah=320, wx=(40, 140), wy=(70, 260), seed=11, foot=(19, 248)):
    rng = np.random.default_rng(seed)
    top, bot = wy
    img = np.zeros((ah, aw, 3), np.uint8)
    _dither_bands(img, 0, top, SKY)
    _cloud(img, round(aw * .20), round(top * .33), 5)
    _cloud(img, round(aw * .80), round(top * .58), 4)
    _hills(img, top - 2, rng)
    walls = _rocks(aw, ah, top, bot, wx, rng)
    side = np.ones(aw, bool)
    side[wx[0] - 1:wx[1] + 1] = False
    img[top:bot, side] = walls[top:bot, side]
    # grass lip on the wall tops, with tufts; trees behind it
    for x0, x1 in ((0, wx[0] - 1), (wx[1] + 1, aw)):
        for x, h in ((x0 + 6, 13), (x0 + 15, 9), (x0 + 30, 11)) if x0 == 0 else ((x0 + 8, 10), (x0 + 22, 14), (x0 + 33, 9)):
            if x0 <= x < x1:
                _pine(img, x, top - 5, h)
        _round_tree(img, (x0 + x1) // 2 + (3 if x0 else -2), top - 4, 4)
        img[top - 5:top, x0:x1] = LEAF
        img[top - 1:top + 1, x0:x1] = LEAF_D
        for x in range(x0, x1, 4):
            img[top - 6, x] = LEAF
            img[top - 7, x + 1 if x + 1 < x1 else x] = LEAF_L
    # the river's lip where the water leaves it: calm blue with a highlight curve and a dark edge
    img[top - 6:top, wx[0]:wx[1]] = (70, 140, 196)
    img[top - 6, wx[0]:wx[1]] = (52, 110, 170)
    img[top - 3, wx[0] + 2:wx[1] - 2] = (196, 230, 246)
    img[top - 2, wx[0]:wx[1]:3] = (246, 252, 255)
    # hanging vines near the water and on the outer walls
    for vx, length in ((wx[0] - 4, 34), (wx[0] - 9, 20), (wx[1] + 3, 28), (wx[1] + 10, 42), (5, 24), (aw - 6, 30)):
        for y in range(top, top + length):
            img[y, vx] = LEAF_D
            if y % 4 == 0:
                img[y, vx - 1] = LEAF
            if y % 4 == 2:
                img[y, vx + 1] = LEAF_L
    # the water's outline
    img[top - 6:bot, wx[0] - 1] = INK
    img[top - 6:bot, wx[1]] = INK
    # the pool: deep blue getting darker, the fall's reflection, ripples, stones
    for y in range(bot, ah):
        k = (y - bot) / (ah - bot)
        img[y] = (np.array((34, 78, 120)) * (1 - k) + np.array((14, 30, 54)) * k).astype(np.uint8)
    for x in range(wx[0], wx[1], 3):
        n = rng.integers(10, 30)
        for y in range(bot + 4, min(ah, bot + n), 2):
            img[y, x] = (70, 126, 170)
    rip = gaussian_filter(rng.standard_normal((ah - bot, aw)), (.5, 3)) > .8
    img[bot:][rip] = (58, 104, 146)
    for sx, sy, r in ((12, bot + 30, 7), (aw - 18, bot + 22, 6), (aw - 6, bot + 44, 5)):
        yy, xx = np.mgrid[0:ah, 0:aw]
        m = ((xx - sx) / 1.6) ** 2 + (yy - sy) ** 2 <= r * r
        img[m] = (84, 78, 80)
        img[m & ((xx - sx + 2) ** 2 / 2.5 + (yy - sy + 2) ** 2 <= (r * .55) ** 2)] = (118, 110, 106)
        img[m & ~np.roll(m, 1, 0)] = OUTLINE
        img[m & ~np.roll(m, -1, 1)] = OUTLINE
    # the ledge she stands on, and her shadow
    lx1 = wx[0] - 5
    img[bot - 13:bot - 9, 0:lx1] = (172, 158, 140)
    img[bot - 12, 0:lx1:5] = (196, 182, 160)
    img[bot - 9:bot, 0:lx1] = (112, 100, 92)
    img[bot - 14, 0:lx1] = OUTLINE
    img[bot - 14:bot, lx1] = OUTLINE
    img[bot - 9, 0:lx1] = (84, 74, 70)
    fx, fy = foot
    img[fy - 1:fy + 1, fx - 9:fx + 10] = (130, 118, 104)
    img[fy, fx - 7:fx + 8] = (108, 96, 88)
    return np.repeat(np.repeat(img, S, 0), S, 1)


# the falling water's palette (test_clip.white_tile) and the foam's: deep, shade, light, pale, white
FALL_PAL = np.array([(38, 88, 120), (78, 146, 180), (140, 200, 222), (202, 236, 246), (248, 253, 255)], np.uint8)
BOULDER = [(46, 46, 54), (70, 68, 76), (94, 90, 96), (122, 116, 118)]   # wet rock: shadow, body, lit, highlight


def _disc(m, cx, cy, rx, ry):
    yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]]
    m |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    return m


def front(aw=180, ah=320, wx=(40, 140), wy=(70, 260), seed=5, pal=FALL_PAL):
    """What sits in front of the falling water, static, as an RGBA page-px image (redrawn 2026-12-02): wet boulders
    stacked down both edges, each painted on its own (lit top, highlight row, shadow underneath, outline, moss on the
    upper ones), bulging up to about 14 art px into the water at the top and 3-5 lower down, so the fall is narrow at
    the lip and wide at the foot; a broken white rim where water touches rock; the river above the edge and the lip
    rolling over it; the foam cloud at the foot; a faint dithered mist below art row 240 (well below the cross)."""
    rng = np.random.default_rng(seed)
    x0, x1 = wx
    top, bot = wy
    a = np.zeros((ah, aw, 4), np.uint8)
    yy, xx = np.mgrid[0:ah, 0:aw]
    allowed = (xx >= x0 - 1) & (xx <= x1) & (yy >= top - 7) & (yy < bot - 2)
    rock = np.zeros((ah, aw), bool)

    def put(m, col, al=255):
        a[m] = (*col, al)

    boulders = []
    for side in (0, 1):
        y = top - 9
        while y < bot - 4:
            k = np.clip((y - top) / 120, 0, 1)
            depth = (1 - k) * 12 + k * 2.5 + rng.uniform(0, 2.5)
            hh = rng.uniform(5, 10)
            boulders.append((x0 - 2 if side == 0 else x1 + 1, y + hh, depth + 1, hh, side))
            y += int(1.6 * hh) + int(rng.integers(0, 3))
    boulders.sort(key=lambda b: b[1])                                  # lower boulders drawn last, in front
    for cx, cy, rx, ry, side in boulders:
        m = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1) & allowed
        if not m.any():
            continue
        lx = cx + (-1 if side else 1) * rx * .2                         # the lit part leans towards the water
        lit = ((xx - lx) / (rx * .85)) ** 2 + ((yy - cy + ry * .28) / (ry * .8)) ** 2 <= 1
        put(m, BOULDER[1])
        put(m & lit, BOULDER[2])
        put(m & ~np.roll(m, -2, 0), BOULDER[0])
        put(m & ~np.roll(m, 1, 0) & np.roll(m, -1, 0), BOULDER[3])
        if cy < 200:
            mo = m & ~np.roll(m, 2, 0) & (gaussian_filter(rng.standard_normal((ah, aw)), 1.0) > -.3)
            put(mo, LEAF)
            put(mo & ~np.roll(m, 1, 0), LEAF_L)
        ring = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
        ring &= (xx >= x0) & (xx < x1) | (yy < top)                     # the wall side keeps the wall's own outline
        put(ring, OUTLINE)
        rock |= m
    water = np.zeros((ah, aw), bool)
    water[top:bot, x0:x1] = True
    rim = water & ~rock & (np.roll(rock, 1, 1) | np.roll(rock, -1, 1) | np.roll(rock, 1, 0))
    rim &= gaussian_filter(rng.standard_normal((ah, aw)), .8) > -.5
    put(rim, tuple(pal[4]))
    river = (yy >= top - 6) & (yy < top) & (xx >= x0) & (xx < x1) & ~rock
    put(river, (70, 140, 196))
    put(river & (yy == top - 6), (52, 110, 170))
    put(river & (yy == top - 3), (150, 204, 236))
    put(river & (yy == top - 2) & (xx % 3 == 0), tuple(pal[4]))
    lip = water & (yy < top + 4) & ~rock
    for k, lvl in enumerate((2, 3, 4, 3)):
        put(lip & (yy == top + k), tuple(pal[lvl]))
    m = np.zeros((ah, aw), bool)                                       # the foam cloud at the foot
    for cx in np.linspace(x0 - 8, x1 + 7, 15):
        _disc(m, cx + rng.uniform(-2, 2), bot + rng.uniform(-1, 3), rng.uniform(5, 8.5), rng.uniform(3.5, 5.5))
    for cx in np.linspace(x0 + 2, x1 - 3, 10):                         # smaller puffs rising from it
        _disc(m, cx + rng.uniform(-3, 3), bot - rng.uniform(4, 8), rng.uniform(3, 5.5), rng.uniform(2.5, 4))
    put(m, tuple(pal[4]))
    put(m & ~np.roll(m, -3, 0), tuple(pal[3]))
    put(m & ~np.roll(m, -1, 0), tuple(pal[2]))
    outer = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
    put(outer & ((yy > bot) | ~water), tuple(pal[1]))
    put(outer & (yy <= bot) & water, tuple(pal[3]))
    dens = np.exp(-((yy - bot) / 12.0) ** 2) * np.clip(1 - np.maximum(x0 - 4 - xx, xx - x1 - 4) / 10, 0, 1)
    dens *= .8 + .4 * gaussian_filter(rng.standard_normal((ah, aw)), 2.5)
    on = (dens > BAYER[yy % 4, xx % 4] + .15) & (yy > 240) & (a[..., 3] == 0)
    a[on] = (240, 248, 252, 120)
    return Image.fromarray(np.repeat(np.repeat(a, S, 0), S, 1), 'RGBA')


def vignette(w, h, strength=.30):
    yy, xx = np.mgrid[0:h, 0:w]
    r = ((xx - w / 2) / (w * .62)) ** 2 + ((yy - h * .46) / (h * .62)) ** 2
    return (1 - strength * np.clip(r - .35, 0, 1)).astype(np.float32)[..., None]
