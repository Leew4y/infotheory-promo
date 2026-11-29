"""《他从你眼前消失了》(blindspot): a 44-second vertical film in the grow1 pixel style, rendered frame by frame.

    ~/envs/research/bin/python tools/blindspot/film.py --shots t1,t2,...   -> PNG frames in out/blindspot/shots/
    ~/envs/research/bin/python tools/blindspot/film.py [--out file.mp4]     -> every frame piped to ffmpeg

Storyboard and geometry: films/blindspot/docs/storyboard.md; facts: films/blindspot/docs/facts.md; beats:
tools/blindspot/timeline.py; the review answered in v2: films/blindspot/docs/review_v1.md.
The test (v3): the viewer holds the phone still at about 15 cm, closes the left eye and keeps the right eye on the
"+"; 核算员 walks right and back along the floor, and vanishes each time he passes the right eye's blind spot. From
T_HOLD to T_GONE nothing changes outside his walking band and the "+".
Display lines (32 px and over) drop a trailing ，。：；、 (AGENTS.md, display punctuation).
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
from px import PAL, Canvas, chibi  # noqa: E402
from scenes import REPO, font  # noqa: E402
from timeline import (DUR, T_HOP, T_INS, T_FOCUS, T_HOLD, T_TURN, T_GONE, T_SIGN, T_SIGN2, T_EYE, T_EYE2,  # noqa: E402
                      T_TOP, T_BOTH, T_FILL, T_STAMP, T_END, BLINK, KEYFRAMES)

W, H, FPS = 1080, 1920, 30
NFR = int(round(DUR * FPS))
OUT = os.path.join(REPO, 'out', 'blindspot')

INK, RED, DRED, WALL, WALL_D = PAL['K'], PAL['R'], PAL['r'], PAL['C'], PAL['c']
GREY = (96, 89, 80)            # labels: 5.5:1 on the wall
BLUE = PAL['b']
WOOD, WOOD_D = PAL['T'], PAL['t']

# ---------------------------------------------------------------- the test geometry (storyboard.md)
CROSS = (110, 900)            # fixation "+"
WALK_X0, WALK_X1 = 330, 900   # his walk (centre x): 220-790 px right of the "+"
FIG_CX, FIG_FEET = 830, 1010  # the close-up's position, and the floor line he stands on (his centre 50 px below the +)
FIG_S = 4                     # page px per art px for the test figure (about 70 x 120 px: inside every measured blind spot)
FLOOR_Y = FIG_FEET
NO_SEAM = (440, 1010)         # no plank seams in the two rows under his walk's far part (they would cross the blind spot)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def disp(s):
    """A display line without its trailing ，。：；、 (a line break is the pause); ？！ and dashes stay."""
    return s.rstrip('，。：；、')


def accountant_spr(phase=0):
    """核算员, front view, deadpan, the red stamp in his right hand; phase odd: the two-frame walk's other frame."""
    spr = chibi('bob', 'H', 'V', 'H', glasses=True, face='deadpan', prop='stamp')
    if phase % 2 == 0:
        return spr
    s2 = spr.copy()
    h = s2.h
    s2.g[h - 6:h - 1, :s2.w // 2] = spr.g[h - 7:h - 2, :s2.w // 2]
    return s2


def paste_sprite(im, spr, cx, feet, s, alpha=1.0):
    """Paste an outlined sprite (Canvas) scaled s, centred at cx, its bottom row on y = feet."""
    img = spr.image(scale=s)
    if alpha < 1:
        img.putalpha(img.getchannel('A').point(lambda a: int(a * alpha)))
    im.alpha_composite(img, (int(cx - img.width / 2), int(feet - img.height)))
    return (int(cx - img.width / 2), int(feet - img.height), img.width, img.height)


def room(im):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, FLOOR_Y - 1], fill=WALL)
    d.rectangle([0, FLOOR_Y, W, FLOOR_Y + 23], fill=WALL_D)          # skirting
    d.rectangle([0, FLOOR_Y + 24, W, H], fill=WOOD)
    for y in range(FLOOR_Y + 24 + 66, H, 66):                          # planks
        d.rectangle([0, y, W, y + 5], fill=WOOD_D)
    for i, y in enumerate(range(FLOOR_Y + 24, H, 66)):
        for x in range(((i * 186) % 372) - 372, W, 372):
            if i < 2 and NO_SEAM[0] <= x <= NO_SEAM[1]:
                continue
            d.rectangle([x, y, x + 5, y + 65], fill=WOOD_D)
    return d


def cross(d, lit=False, xy=CROSS, arm=36, th=7):
    x, y = xy
    col = RED if lit else INK
    d.rectangle([x - arm, y - th, x + arm, y + th], fill=col)
    d.rectangle([x - th, y - arm, x + th, y + arm], fill=col)


def say(d, xy, s, size, fill=INK, weight=900, anchor='la'):
    d.text(xy, s, font=font(size, weight), fill=fill, anchor=anchor)


def headline(d, lines, y=260, size=68, fills=None):
    """Big centred display lines at the top (far from the figure)."""
    for i, s in enumerate(lines):
        say(d, (W // 2, y + i * (size + 22)), disp(s), size, fill=(fills[i] if fills else INK), anchor='ma')


def hop(t):
    """Page px the figure is lifted at time t: one hop of 0.3 s at T_HOP, in whole art px."""
    x = (t - T_HOP) / 0.3
    if 0 <= x <= 1:
        return FIG_S * round(6 * math.sin(math.pi * x))
    return 0


def walk_x(t):
    """His centre x: at WALK_X0, right to WALK_X1 from T_HOLD to T_TURN, back from T_TURN to T_GONE (whole art px)."""
    if T_HOLD <= t < T_TURN:
        x = WALK_X0 + (WALK_X1 - WALK_X0) * (t - T_HOLD) / (T_TURN - T_HOLD)
    elif T_TURN <= t < T_GONE:
        x = WALK_X1 - (WALK_X1 - WALK_X0) * (t - T_TURN) / (T_GONE - T_TURN)
    else:
        x = WALK_X0
    return FIG_S * round(x / FIG_S)


def test_page(t):
    im = Image.new('RGBA', (W, H), WALL + (255,))
    d = room(im)
    lit = T_HOLD <= t < T_GONE and (t - T_HOLD) % BLINK < 0.15
    cross(d, lit)
    x = walk_x(t)
    phase = int(t * 4) if T_HOLD <= t < T_GONE else 0
    sign = t >= T_SIGN
    if sign:   # the stick behind him, the board popping up above his head
        k = min(1.0, (t - T_SIGN) / 0.18)
        g = 0.85 + 0.15 * k + 0.08 * math.sin(math.pi * k)      # a small overshoot
        cx, cy = x, FIG_FEET - 120 - 110
        d.rectangle([x - 3, cy, x + 3, FIG_FEET - 50], fill=WOOD_D)
    paste_sprite(im, accountant_spr(phase), x, FIG_FEET - hop(t), FIG_S)
    if sign:
        hw, hh = int(140 * g), int(48 * g)
        d.rectangle([cx - hw, cy - hh, cx + hw, cy + hh], fill=INK)
        d.rectangle([cx - hw + 6, cy - hh + 6, cx + hw - 6, cy + hh - 6], fill=PAL['W'])
        say(d, (cx, cy), '我一直在这儿', int(42 * g), anchor='mm')
    if t < T_FOCUS:
        headline(d, ['他马上会从你眼前消失。'])
    elif t < T_GONE:
        headline(d, ['盯住 +，别看他。'])
    elif t < T_SIGN2:
        headline(d, ['走到半路，他是不是没了？'], size=64)
    else:
        headline(d, ['他一直都在——', '是你的眼睛把他弄丢了。'], size=62)
    if t < T_GONE:
        ins = [('① 手机离眼睛 15 厘米，别动', 54, 900), ('② 闭上左眼', 54, 900), ('③ 右眼一直盯住 +', 54, 900),
               ('（他会走过去，再走回来）', 44, 700)]
        y = 500
        for (s, size, wt), t0 in zip(ins, T_INS):
            if t >= t0:
                say(d, (110, y), s, size, weight=wt)
            y += size + 28
    return im


def eye_page(t):
    """The right eye cut horizontally, seen from above (front at the top, the nose to the left). The "+" straight
    ahead images on the back of the eye (seen); 核算员, 15 degrees to the right as seen from the lens, images on the
    nose side of the back, where the optic nerve leaves (not seen). Rays cross at the lens."""
    S = 6
    im = Image.new('RGBA', (W, H), WALL + (255,))
    c = Canvas(180, 320)
    cx, cy, r = 90, 180, 48                    # art px; page centre (540, 1080)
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
    # the optic nerve leaves the back wall 26 degrees from straight back (from the eye's centre), toward the nose:
    # seen from the lens that is about 15 degrees off the line to the fovea
    ang = math.radians(90 + 26)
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
    plus = (node[0], 440)
    dx, dy = node[0] - hole[0], node[1] - hole[1]
    f = (480 - node[1]) / dy
    man = (node[0] + dx * f, 480)
    cross(d, xy=plus, arm=30)
    spr = accountant_spr().image(scale=4)
    im.alpha_composite(spr, (int(man[0] - spr.width / 2), int(man[1] - spr.height + 20)))
    k = ease((t - T_EYE) / 1.4)
    for (p0, p1), ff, col in (((plus, node), min(1, k * 2), PAL['Y']), ((node, fovea), max(0, k * 2 - 1), PAL['Y']),
                              (((man[0], man[1] - 40), node), min(1, k * 2), RED), ((node, hole), max(0, k * 2 - 1), RED)):
        if ff > 0:
            d.line([p0, (p0[0] + (p1[0] - p0[0]) * ff, p0[1] + (p1[1] - p0[1]) * ff)], fill=col, width=10)
    if k >= 1:
        d.ellipse([fovea[0] - 16, fovea[1] - 16, fovea[0] + 16, fovea[1] + 16], fill=PAL['Y'], outline=INK, width=4)
        say(d, (fovea[0] + 36, fovea[1] + 10), '看得见 +', 44, fill=INK, anchor='la')
        rr = 30
        d.ellipse([hole[0] - rr, hole[1] - rr, hole[0] + rr, hole[1] + rr], outline=RED, width=9)
    if t >= T_EYE2:
        say(d, (hole[0] - 50, hole[1] - 40), '看不见他', 44, fill=DRED, anchor='rb')
    say(d, (P(cx - r, 0)[0] - 20, node[1] - 24), '晶状体', 40, fill=GREY, weight=700, anchor='ra')
    say(d, (hole[0] - 90, hole[1] + 40), '视神经', 40, fill=GREY, weight=700, anchor='ra')
    say(d, (P(cx - r, 0)[0] - 20, P(0, cy)[1]), '鼻子这边', 40, fill=GREY, weight=700, anchor='ra')
    if t >= T_EYE2:
        headline(d, ['视神经从这里出去，', '这里没有感光细胞。'], y=180, size=60, fills=[INK, RED])
    else:
        headline(d, ['从上往下，看你的右眼：'], y=200, size=60)
    return im


def head_top():
    """A head seen from above, art px: hair, two ears, a nose pointing up; eyes drawn on the page."""
    c = Canvas(48, 56)
    for y in range(c.h):
        for x in range(c.w):
            if ((x - 23.5) / 20) ** 2 + ((y - 30) / 24) ** 2 <= 1:
                c.px(x, y, 'S' if y < 18 else 'H')     # the face side (front) shows skin
    c.rect(1, 26, 3, 34, 'S'); c.rect(44, 26, 46, 34, 'S')   # ears
    c.rect(22, 3, 25, 7, 'S'); c.rect(23, 1, 24, 2, 'S')     # nose
    c.rect(14, 22, 33, 24, 'h')                                # a parting highlight
    return c.outline()


def top_page(t, both=False):
    """Seen from above: a head, the right eye's line of sight to the "+", and 核算员 in the blind spot 15 degrees
    outside it (unseen); with both eyes open the left eye's field covers him (seen)."""
    S = 6
    im = Image.new('RGBA', (W, H), WALL + (255,))
    hd = head_top().image(scale=S)
    hx, hy = 480, 1260
    im.alpha_composite(hd, (hx - hd.width // 2, hy))
    d = ImageDraw.Draw(im)
    eyes = {'L': (hx - 10 * S, hy + 13 * S), 'R': (hx + 10 * S, hy + 13 * S)}
    for k, (x, y) in eyes.items():
        if k == 'L' and not both:     # closed: a line
            d.rectangle([x - 28, y - 4, x + 28, y + 4], fill=INK)
            continue
        d.rectangle([x - 28, y - 17, x + 28, y + 17], fill=PAL['W'], outline=INK, width=5)
        d.rectangle([x - 11, y - 11, x + 11, y + 11], fill=INK)
    L = 700
    rx, ry = eyes['R']
    gx, gy = rx, ry - L
    ang = math.radians(15)
    bx, by = rx + L * math.sin(ang), ry - L * math.cos(ang)
    lx, ly = eyes['L']
    if both:
        a0, a1 = math.radians(-55), math.radians(42)
        pts = [(lx, ly)] + [(lx + 900 * math.sin(a0 + (a1 - a0) * i / 24), ly - 900 * math.cos(a0 + (a1 - a0) * i / 24)) for i in range(25)]
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).polygon(pts, fill=PAL['M'] + (80,))
        im.alpha_composite(ov)
        d = ImageDraw.Draw(im)
        say(d, (lx - 240, ly - 420), '左眼的视野', 44, fill=BLUE, weight=800, anchor='ma')
        d.line([(lx, ly), (bx, by + 40)], fill=BLUE, width=8)
    d.line([(rx, ry), (gx, gy)], fill=INK, width=8)
    cross(d, xy=(gx, gy), arm=30)
    say(d, (gx - 50, gy - 22), '你盯着的 +', 40, fill=GREY, weight=700, anchor='ra')
    k = 1.0 if both else ease((t - T_TOP) / 0.8)
    for i in range(20):
        f0, f1 = i / 20, (i + 0.55) / 20
        if f0 < k:
            d.line([(rx + (bx - rx) * f0, ry + (by - ry) * f0), (rx + (bx - rx) * min(f1, k), ry + (by - ry) * min(f1, k))], fill=RED, width=8)
    if k >= 1:
        if both:
            paste_sprite(im, accountant_spr(), bx, by + 60, 4)
            d = ImageDraw.Draw(im)
            say(d, (bx, by - 90), '左眼看得见他', 44, fill=BLUE, weight=900, anchor='mb')
        else:
            paste_sprite(im, accountant_spr(), bx, by + 60, 4, alpha=0.22)
            d = ImageDraw.Draw(im)
            x0, y0, x1, y1 = bx - 50, by - 70, bx + 50, by + 70   # a dashed red frame round where he is
            for a in range(0, 100, 20):
                d.line([(x0 + a, y0), (x0 + a + 10, y0)], fill=RED, width=5); d.line([(x0 + a, y1), (x0 + a + 10, y1)], fill=RED, width=5)
            for a in range(0, 140, 20):
                d.line([(x0, y0 + a), (x0, y0 + a + 10)], fill=RED, width=5); d.line([(x1, y0 + a), (x1, y0 + a + 10)], fill=RED, width=5)
            say(d, (bx, by - 90), '盲点：看不见他', 44, fill=DRED, anchor='mb')
        ar = 300
        d.arc([rx - ar, ry - ar, rx + ar, ry + ar], start=-90, end=-75, fill=RED, width=8)
        say(d, (rx + 110, ry - ar - 64), '15°', 52, fill=DRED, anchor='la')
    say(d, (hx + 170, eyes['R'][1]), '右眼', 40, fill=GREY, weight=700, anchor='lm')
    say(d, (hx - 170, eyes['L'][1]), '左眼' if both else '左眼（闭着）', 40, fill=GREY, weight=700, anchor='rm')
    if both:
        headline(d, ['平时两只眼都睁着，', '另一只眼替它看。'], size=64)
    else:
        headline(d, ['这叫盲点：', '在你盯着的地方外侧约 15 度'], size=54)
    return im


def fill_page(t):
    """Close-up (2x) on 核算员 against the wall: a pixel brush paints the wall down over him; then the stamp."""
    base = Image.new('RGBA', (W, H), WALL + (255,))
    room(base)
    paste_sprite(base, accountant_spr(), FIG_CX, FIG_FEET, FIG_S)
    d = ImageDraw.Draw(base)
    k = ease((t - T_FILL) / (T_STAMP - T_FILL - 0.15))
    x0, x1 = FIG_CX - 44, FIG_CX + 44
    top = FIG_FEET - 132
    y = int(top + (FIG_FEET - top) * k)
    if k > 0:
        d.rectangle([x0, top, x1, y], fill=WALL)
    if 0 < k < 1:
        bx = int(x0 + (x1 - x0) * (0.5 + 0.5 * math.sin(t * 25)))
        d.rectangle([bx - 18, y - 6, bx + 18, y + 10], fill=PAL['Y'], outline=INK, width=4)   # the brush head
        d.rectangle([bx - 5, y - 70, bx + 5, y - 6], fill=WOOD, outline=INK, width=3)
    # the close-up: a 540 x 960 window round him, scaled 2x (nearest: the pixels stay square)
    wx, wy = FIG_CX - 330, FIG_FEET - 620
    im = base.crop((wx, wy, wx + 540, wy + 960)).resize((W, H), Image.NEAREST)
    d = ImageDraw.Draw(im)
    if t >= T_STAMP:
        s = min(1.0, (t - T_STAMP) / 0.12)
        g = 1.3 - 0.3 * s
        sx, sy = (FIG_CX - wx) * 2, (top + 66 - wy) * 2
        w2, h2 = int(190 * g), int(80 * g)
        d.rectangle([sx - w2, sy - h2, sx + w2, sy + h2], outline=RED, width=12)
        say(d, (sx, sy), '已补图', int(96 * g), fill=RED, anchor='mm')
    headline(d, ['闭上一只眼，', '大脑就拿旁边的墙把洞补上'], size=62)
    return im


def end_page(t):
    im = Image.new('RGBA', (W, H), WALL + (255,))
    d = room(im)
    cross(d)
    paste_sprite(im, accountant_spr(), WALK_X0, FIG_FEET, FIG_S)
    headline(d, ['发给朋友，', '让 TA 也把我弄丢一次'], size=68)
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
    # keyframes only on the beats (none inside the still test), no scene-cut keyframes
    kf = ','.join(f'{x:.3f}' for x in KEYFRAMES)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium',
                           '-x264-params', 'keyint=900:min-keyint=1:scenecut=0', '-force_key_frames', kf, out],
                          stdin=subprocess.PIPE)
    for i in range(NFR):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == '__main__':
    main()
