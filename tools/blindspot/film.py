"""《他从你眼前消失了》(blindspot): a 34-second vertical film in the grow1 pixel style, rendered frame by frame.

    ~/envs/research/bin/python tools/blindspot/film.py --shots t1,t2,...   -> PNG frames in out/blindspot/shots/
    ~/envs/research/bin/python tools/blindspot/film.py [--out file.mp4]     -> every frame piped to ffmpeg

Storyboard and geometry: films/blindspot/docs/storyboard.md; facts: films/blindspot/docs/facts.md.
The first 20 seconds are a blind-spot test: the viewer closes the left eye and fixes the right eye on the "+"; at
the right distance the figure falls in the right eye's blind spot. During the test nothing near the figure changes.
frame(t) is a pure function of t.
"""
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
sys.path.insert(0, HERE)
from px import PAL, Canvas, chibi, trim  # noqa: E402
from scenes import REPO, font  # noqa: E402

W, H, FPS = 1080, 1920, 30
from timeline import (DUR, T_INS, T_HOLD, T_GONE, T_SIGN, T_EYE, T_EYE2, T_TOP, T_BOTH, T_FILL, T_STAMP,  # noqa: E402
                      T_END, BLINK)
NFR = int(round(DUR * FPS))
OUT = os.path.join(REPO, 'out', 'blindspot')

INK, RED, WALL, WALL_D, GREY = PAL['K'], PAL['R'], PAL['C'], PAL['c'], (120, 112, 100)
WOOD, WOOD_D = PAL['T'], PAL['t']

# ---------------------------------------------------------------- the test geometry (storyboard.md)
CROSS = (150, 900)            # fixation "+"
FIG_CX, FIG_FEET = 830, 1046  # the figure's centre x and the floor line it stands on
FIG_S = 5                     # page px per art px for the test figure (smaller than the 6x scenes: a safer fit)
FLOOR_Y = FIG_FEET



def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def accountant_spr(sign=False):
    """核算员, front view, deadpan; the red stamp in the right hand, or the right arm raised holding a sign's stick."""
    if not sign:
        return chibi('bob', 'H', 'V', 'H', glasses=True, face='deadpan', prop='stamp')
    c = chibi('bob', 'H', 'V', 'H', glasses=True, face='deadpan', prop=None)
    return c


def paste_sprite(im, spr, cx, feet, s):
    """Paste an outlined sprite (Canvas) scaled s, centred at cx, its bottom row on y = feet."""
    img = spr.image(scale=s)
    im.alpha_composite(img, (int(cx - img.width / 2), int(feet - img.height)))
    return (int(cx - img.width / 2), int(feet - img.height), img.width, img.height)


def room(im):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, FLOOR_Y - 1], fill=WALL)
    d.rectangle([0, FLOOR_Y, W, FLOOR_Y + 23], fill=WALL_D)          # skirting
    d.rectangle([0, FLOOR_Y + 24, W, H], fill=WOOD)
    for y in range(FLOOR_Y + 24 + 66, H, 66):                          # planks (6-px grid)
        d.rectangle([0, y, W, y + 5], fill=WOOD_D)
    for i, y in enumerate(range(FLOOR_Y + 24, H, 66)):
        for x in range(((i * 186) % 372) - 372, W, 372):
            d.rectangle([x, y, x + 5, y + 65], fill=WOOD_D)
    return d


def cross(d, lit=False):
    x, y = CROSS
    col = RED if lit else INK
    d.rectangle([x - 36, y - 7, x + 36, y + 7], fill=col)
    d.rectangle([x - 7, y - 36, x + 7, y + 36], fill=col)


def say(d, xy, s, size, fill=INK, weight=900, anchor='la'):
    d.text(xy, s, font=font(size, weight), fill=fill, anchor=anchor)


def headline(d, lines, alpha=1.0, y=260, size=68):
    """Big centred lines at the top (far from the figure)."""
    col = tuple(int(WALL[i] + (INK[i] - WALL[i]) * alpha) for i in range(3))
    for i, s in enumerate(lines):
        say(d, (W // 2, y + i * (size + 22)), s, size, fill=col, anchor='ma')


def test_page(t):
    im = Image.new('RGBA', (W, H), WALL + (255,))
    d = room(im)
    # the "+" blinks red briefly once a second during the hold (helps keep the eye on it)
    lit = T_HOLD <= t < T_GONE and (t - T_HOLD) % BLINK < 0.15
    cross(d, lit)
    sign = t >= T_SIGN
    paste_sprite(im, accountant_spr(sign), FIG_CX, FIG_FEET, FIG_S)
    if sign:   # the sign rises on its stick from the raised hand
        k = ease((t - T_SIGN) / 0.35)
        top = int(FIG_FEET - 150 - 40 - 120 * k)
        d.rectangle([FIG_CX + 34, top + 70, FIG_CX + 40, FIG_FEET - 70], fill=WOOD_D)          # stick
        d.rectangle([FIG_CX - 150, top - 10, FIG_CX + 130, top + 80], fill=INK)
        d.rectangle([FIG_CX - 144, top - 4, FIG_CX + 124, top + 74], fill=PAL['W'])
        say(d, (FIG_CX - 10, top + 35), '我一直在这儿', 40, anchor='mm')
    # words
    if t < T_INS[0]:
        headline(d, ['他马上会从你眼前消失。'], alpha=ease(t / 0.25) if t > 0 else 1.0)
    elif t < T_HOLD:
        headline(d, ['他马上会从你眼前消失。'])
    elif t < T_GONE:
        headline(d, ['盯住 +，别看他。'])
    elif t < T_SIGN:
        headline(d, ['他不见了吧？'])
    else:
        headline(d, ['画面一帧都没动——', '是你的眼睛把他弄丢了。'], size=62)
    if t < T_GONE:
        ins = [('① 闭上左眼', 54, INK), ('② 右眼盯住 +', 54, INK), ('③ 手机慢慢拿近', 54, INK),
               ('（点一下暂停，可以慢慢试）', 36, GREY)]
        y = 520
        for (s, size, col), t0 in zip(ins, T_INS):
            if t >= t0 or t >= T_HOLD:
                say(d, (110, y), s, size, fill=col, weight=900 if size > 40 else 600)
            y += size + 26
    return im


def eye_page(t):
    """The right eye cut horizontally, seen from above (front at the top, the nose to the left). The "+" straight
    ahead images on the back of the eye (seen); 核算员, 15 degrees to the right, images on the nose side of the back,
    where the optic nerve leaves (not seen). Rays cross at the lens."""
    S = 6
    im = Image.new('RGBA', (W, H), WALL + (255,))
    c = Canvas(180, 320)
    cx, cy, r = 90, 206, 48                    # art px; page centre (540, 1236)
    for y in range(c.h):
        for x in range(c.w):
            dd = math.hypot(x - cx, y - cy)
            if dd <= r:
                c.px(x, y, 'W' if dd < r - 5 else ('P' if dd < r - 2 else 'p'))
    for y in range(cy - r - 8, cy - r + 3):    # cornea bulge at the top
        for x in range(cx - 24, cx + 25):
            if ((y - (cy - r + 3)) / 10) ** 2 + ((x - cx) / 24) ** 2 <= 1:
                c.px(x, y, 'L')
    lens_y = cy - r + 14
    for y in range(lens_y - 7, lens_y + 8):    # lens
        for x in range(cx - 20, cx + 21):
            if ((y - lens_y) / 7) ** 2 + ((x - cx) / 20) ** 2 <= 1:
                c.px(x, y, 'l')
    ang = math.radians(90 + 15)                # optic nerve: the back wall, 15 degrees to the nose side (left)
    ex, ey = cx + (r - 3) * math.cos(ang), cy + (r - 3) * math.sin(ang)
    for k in range(0, 34):
        y = int(ey + k)
        xc = ex - k * 0.45
        c.rect(int(xc - 8), y, int(xc + 8), y, 'O' if k > 3 else 'o')
    im.alpha_composite(c.outline().image(scale=S), (-S, -S))
    d = ImageDraw.Draw(im)
    P = lambda x, y: (x * S, y * S)  # noqa: E731
    node = P(cx, lens_y)
    fovea = P(cx, cy + r - 4)
    hole = P(ex, ey)
    # the "+" straight ahead, 核算员 up and to the right (the ray to him continues the ray to the optic nerve)
    plus = (node[0], 460)
    dx, dy = node[0] - hole[0], node[1] - hole[1]
    f = (490 - node[1]) / dy
    man = (node[0] + dx * f, 490)
    d.rectangle([plus[0] - 30, plus[1] - 7, plus[0] + 30, plus[1] + 7], fill=INK)
    d.rectangle([plus[0] - 7, plus[1] - 30, plus[0] + 7, plus[1] + 30], fill=INK)
    spr = chibi('bob', 'H', 'V', 'H', glasses=True, face='deadpan', prop='stamp').image(scale=4)
    im.alpha_composite(spr, (int(man[0] - spr.width / 2), int(man[1] - spr.height + 20)))
    k = ease((t - T_EYE) / 1.4)
    for (p0, p1), ff, col in (((plus, node), min(1, k * 2), PAL['Y']), ((node, fovea), max(0, k * 2 - 1), PAL['Y']),
                              (((man[0], man[1] - 40), node), min(1, k * 2), RED), ((node, hole), max(0, k * 2 - 1), RED)):
        if ff > 0:
            d.line([p0, (p0[0] + (p1[0] - p0[0]) * ff, p0[1] + (p1[1] - p0[1]) * ff)], fill=col, width=10)
    if k >= 1:
        d.ellipse([fovea[0] - 16, fovea[1] - 16, fovea[0] + 16, fovea[1] + 16], fill=PAL['Y'], outline=INK, width=4)
        say(d, (fovea[0] + 36, fovea[1] + 14), '看得见 +', 40, fill=INK, anchor='la')
        rr = 30
        d.ellipse([hole[0] - rr, hole[1] - rr, hole[0] + rr, hole[1] + rr], outline=RED, width=9)
    say(d, (P(cx + r, 0)[0] + 24, node[1] - 20), '晶状体', 36, fill=GREY, weight=700, anchor='la')
    say(d, (hole[0] - 110, hole[1] + 110), '视神经', 36, fill=GREY, weight=700, anchor='ra')
    say(d, (P(cx - r, 0)[0] - 20, P(0, cy)[1]), '鼻子这边', 32, fill=GREY, weight=600, anchor='ra')
    if t >= T_EYE2:
        say(d, (W // 2, 190), '视神经从这里出去，', 60, fill=INK, anchor='ma')
        say(d, (W // 2, 270), '这里没有感光细胞。', 60, fill=RED, anchor='ma')
    else:
        headline(d, ['从上往下，看你的右眼：'], y=200, size=60)
    return im


def head_top():
    """A head seen from above, art px: hair, two ears, a nose pointing up; eyes drawn on the page."""
    c = Canvas(48, 56)
    for y in range(c.h):
        for x in range(c.w):
            if ((x - 23.5) / 20) ** 2 + ((y - 30) / 24) ** 2 <= 1:
                c.px(x, y, 'H')
    for y in range(c.h):
        for x in range(c.w):
            if ((x - 23.5) / 20) ** 2 + ((y - 30) / 24) ** 2 <= 1 and y < 18:
                c.px(x, y, 'S')                    # the face side (front) shows skin
    c.rect(1, 26, 3, 34, 'S'); c.rect(44, 26, 46, 34, 'S')   # ears
    c.rect(22, 3, 25, 7, 'S'); c.rect(23, 1, 24, 2, 'S')     # nose
    c.rect(14, 22, 33, 24, 'h')                                # a parting highlight
    return c.outline()


def top_page(t, both=False):
    """Seen from above: a head, the right eye's line of sight to the "+", and the blind spot 15 degrees outside it."""
    S = 6
    im = Image.new('RGBA', (W, H), WALL + (255,))
    hd = head_top().image(scale=S)
    hx, hy = 480, 1300
    im.alpha_composite(hd, (hx - hd.width // 2, hy))
    d = ImageDraw.Draw(im)
    eyes = {'L': (hx - 10 * S, hy + 13 * S), 'R': (hx + 10 * S, hy + 13 * S)}
    for k, (x, y) in eyes.items():
        d.rectangle([x - 15, y - 9, x + 15, y + 9], fill=PAL['W'], outline=INK, width=4)
        d.rectangle([x - 6, y - 6, x + 6, y + 6], fill=INK)
    L = 720
    rx, ry = eyes['R']
    gx, gy = rx, ry - L
    ang = math.radians(15)
    bx, by = rx + L * math.sin(ang), ry - L * math.cos(ang)
    if both:
        lx, ly = eyes['L']
        a0, a1 = math.radians(-55), math.radians(42)
        pts = [(lx, ly)] + [(lx + 900 * math.sin(a0 + (a1 - a0) * i / 24), ly - 900 * math.cos(a0 + (a1 - a0) * i / 24)) for i in range(25)]
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).polygon(pts, fill=PAL['M'] + (80,))
        im.alpha_composite(ov)
        d = ImageDraw.Draw(im)
        say(d, (lx - 250, ly - 430), '左眼的视野', 40, fill=PAL['b'], weight=800, anchor='ma')
    d.line([(rx, ry), (gx, gy)], fill=INK, width=8)
    d.rectangle([gx - 30, gy - 7, gx + 30, gy + 7], fill=INK); d.rectangle([gx - 7, gy - 30, gx + 7, gy + 30], fill=INK)
    say(d, (gx - 50, gy - 20), '你盯着的 +', 36, fill=GREY, weight=700, anchor='ra')
    k = 1.0 if both else ease((t - T_TOP) / 0.8)
    for i in range(20):
        f0, f1 = i / 20, (i + 0.55) / 20
        if f0 < k:
            d.line([(rx + (bx - rx) * f0, ry + (by - ry) * f0), (rx + (bx - rx) * min(f1, k), ry + (by - ry) * min(f1, k))], fill=RED, width=8)
    if k >= 1:
        d.rectangle([bx - 30, by - 30, bx + 30, by + 30], fill=RED, outline=INK, width=5)
        say(d, (bx + 50, by - 20), '盲点', 46, fill=RED, anchor='la')
        ar = 300
        d.arc([rx - ar, ry - ar, rx + ar, ry + ar], start=-90, end=-75, fill=RED, width=8)
        say(d, (rx + 110, ry - ar - 64), '15°', 48, fill=RED, anchor='la')
    say(d, (eyes['R'][0] + 70, eyes['R'][1] + 10), '右眼', 36, fill=GREY, weight=700, anchor='la')
    say(d, (eyes['L'][0] - 70, eyes['L'][1] + 10), '左眼（闭着）' if not both else '左眼', 36, fill=GREY, weight=700, anchor='ra')
    if both:
        headline(d, ['平时两只眼都睁着，', '另一只眼替它看。'], size=64)
    else:
        headline(d, ['这叫盲点：在你盯着的', '地方外侧，大约 15 度。'], size=62)
    return im


def fill_page(t):
    im = test_page(min(t, T_SIGN - 0.01))
    d = ImageDraw.Draw(im)
    # cover the old headline and instruction area with wall
    d.rectangle([0, 200, W, 820], fill=WALL)
    cross(d)
    k = ease((t - T_FILL) / (T_STAMP - T_FILL - 0.15))
    x0, x1 = FIG_CX - 60, FIG_CX + 60
    top = FIG_FEET - 170
    y = int(top + (FIG_FEET - top) * k)
    d.rectangle([x0, top, x1, y], fill=WALL)                      # the brush paints the wall down over him
    if 0 < k < 1:
        bx = int(x0 + (x1 - x0) * (0.5 + 0.5 * math.sin(t * 25)))
        d.rectangle([bx - 18, y - 6, bx + 18, y + 10], fill=PAL['Y'], outline=INK, width=4)   # the brush head
        d.rectangle([bx - 5, y - 70, bx + 5, y - 6], fill=WOOD, outline=INK, width=3)
    if t >= T_STAMP:
        s = min(1.0, (t - T_STAMP) / 0.12)
        sx, sy = FIG_CX, top + 70
        w2 = int(120 * (2 - s))
        d.rectangle([sx - w2, sy - w2 // 2, sx + w2, sy + w2 // 2], outline=RED, width=8)
        say(d, (sx, sy), '已补图', int(46 * (2 - s)), fill=RED, anchor='mm')
    headline(d, ['闭上一只眼，大脑就拿旁边的墙，', '把洞补上。'], size=58)
    return im


def end_page(t):
    im = test_page(0.5)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 200, W, 820], fill=WALL)
    cross(d)
    headline(d, ['发给朋友，', '看他能不能找到我。'], size=68)
    say(d, (W // 2, 560), '1668 年，法国人马略特第一个发现了盲点', 36, fill=GREY, weight=600, anchor='ma')
    return im


def frame(t):
    if t < T_EYE:
        im = test_page(t)
    elif t < T_TOP:
        im = eye_page(t)
    elif t < T_BOTH:
        im = top_page(t)
    elif t < T_FILL:
        im = top_page(t, both=True)
    elif t < T_END:
        im = fill_page(t)
    else:
        im = end_page(t)
    return im.convert('RGB')


def main():
    os.makedirs(OUT, exist_ok=True)
    if '--shots' in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]
        sd = os.path.join(OUT, 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in ts:
            p = os.path.join(sd, f't{t:06.2f}.png')
            frame(t).save(p)
            print(p)
        return
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(OUT, 'blindspot_silent.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium', out],
                          stdin=subprocess.PIPE)
    for i in range(NFR):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == '__main__':
    main()
