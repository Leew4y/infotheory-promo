"""《有样东西一直在变》(changeblind): the 核算员's pixel office, in which the wall slowly changes colour.
Gradual change blindness: when a change is gradual enough, its signal does not draw attention and a large change can
go unnoticed (Simons, Franconeri & Reimer 2000, Perception 29(10):1143-54, abstract read on PubMed, PMID 11220207).

    ~/envs/research/bin/python tools/changeblind/office.py --test          -> films/changeblind/docs/test_v1.mp4
    ~/envs/research/bin/python tools/changeblind/office.py --shots 0,10,24 -> out/changeblind/shots/

The test clip is not the film: a 27 s check of whether a viewer who is told "something will change" still misses it.
The scene is drawn on an art grid of 135 x 240 cells, 8 page px each (1080 x 1920). The wall is left empty in the art
and filled with the current wall colour, so only the wall changes; distractors (stamping, the clock's second hand,
steam, the cat's tail, a drifting cloud) keep moving. frame(t) is a pure function of t.
Display lines (32 px and over) drop a trailing ，。：；、 (AGENTS.md, display punctuation).
"""
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
from px import PAL, Canvas, chibi, cat  # noqa: E402
from scenes import REPO, font  # noqa: E402

W, H, FPS, S = 1080, 1920, 30, 8
AW, AH = W // S, H // S
INK, RED, GREY = PAL['K'], PAL['R'], (96, 89, 80)

WALL0, WALL1 = (238, 229, 208), (190, 224, 200)       # cream (PAL 'C') -> mint
SKIRT0, SKIRT1 = (210, 196, 166), (158, 194, 170)     # the skirting board follows the wall
CH0, CH1 = 1.0, 19.0                                  # the change runs linearly over these seconds
T_UP, T_REW, T_SPLIT, T_END = 20.0, 22.0, 23.0, 27.0  # time's up; rewind (1 s); before/after; end of the test
FLOOR = 160                                           # art row of the skirting's top (before the shift DY)
DY = 16                                               # the whole office is drawn 16 art rows lower on the page


def lerp(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def change_k(t):
    """How far the wall has changed at t (0 = cream, 1 = mint)."""
    if t < T_UP:
        return min(1.0, max(0.0, (t - CH0) / (CH1 - CH0)))
    if t < T_REW:
        return 1.0
    if t < T_SPLIT:
        return 1.0 - (t - T_REW) / (T_SPLIT - T_REW)
    return 0.0


def disp(s):
    return s.rstrip('，。：；、')


# ---------------------------------------------------------------- the static art (everything but the wall)

def static_art():
    c = Canvas(AW, AH)
    # floor: wood with plank seams
    c.rect(0, FLOOR + 3, AW - 1, AH - 1, 'T')
    for y in range(FLOOR + 3 + 8, AH, 8):
        c.hline(0, AW - 1, y, 't')
    for i, y in enumerate(range(FLOOR + 3, AH, 8)):
        for x in range((i * 23) % 46 - 46, AW, 46):
            c.vline(x, y, y + 7, 't')
    # window (left): outline, white frame, sky, mullions, sill
    x0, y0, x1, y1 = 8, 70, 50, 108
    c.rect(x0, y0, x1, y1, 'K')
    c.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, 'W')
    c.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, 'M')
    c.rect(x0 + 3, (y0 + y1) // 2 + 6, x1 - 3, y1 - 3, 'm')
    c.vline((x0 + x1) // 2, y0 + 1, y1 - 1, 'W'); c.hline(x0 + 1, x1 - 1, (y0 + y1) // 2, 'W')
    c.rect(x0 - 2, y1 + 1, x1 + 2, y1 + 2, 'w'); c.hline(x0 - 2, x1 + 2, y1 + 3, 'K')
    # clock face (right); the hands are drawn per frame
    cx, cy, r = 102, 80, 10
    for y in range(cy - r - 1, cy + r + 2):
        for x in range(cx - r - 1, cx + r + 2):
            d = math.hypot(x - cx, y - cy)
            if d <= r - 0.5:
                c.px(x, y, 'W')
            elif d <= r + 0.6:
                c.px(x, y, 'K')
    for a in range(12):
        ang = a * math.pi / 6
        for q in range(r - 2 if a % 3 else r - 3, r - 1):
            c.px(round(cx + q * math.sin(ang)), round(cy - q * math.cos(ang)), 'K')
    # shelf with books (right, below the clock); the cat sits on it
    c.rect(86, 118, 130, 119, 'T'); c.hline(86, 130, 120, 't')
    c.rect(90, 122, 91, 126, 't'); c.rect(125, 122, 126, 126, 't')
    bx = 89
    for col, h in (('B', 13), ('G', 11), ('Y', 14), ('b', 12), ('O', 10)):
        c.rect(bx, 118 - h, bx + 2, 117, col); c.vline(bx + 3, 118 - h, 117, 'K')
        bx += 4
    c.blit(cat(), 112, 118 - cat().h)
    # plant (left, on the floor)
    c.rect(9, 150, 21, 162, 'E'); c.rect(8, 148, 22, 150, 'e'); c.rect(10, 160, 20, 162, 'e')
    for (x, y, k) in ((15, 128, 'G'), (11, 134, 'G'), (19, 133, 'g'), (13, 140, 'g'), (17, 139, 'G'), (15, 144, 'G')):
        c.rect(x - 3, y, x + 3, y + 5, k); c.vline(x, y + 5, 148, 'g')
    return c


def desk_art():
    """Desk, monitor, papers and mug: drawn over the 核算员 (she stands behind the desk)."""
    c = Canvas(AW, AH)
    c.rect(24, 138, 124, 141, 'T'); c.hline(24, 124, 138, 'y'); c.hline(24, 124, 141, 't')
    c.rect(28, 142, 120, FLOOR + 2, 't')
    c.rect(82, 145, 116, 152, 'T'); c.rect(82, 154, 116, FLOOR, 'T')        # two drawers
    c.rect(97, 148, 101, 149, 'y'); c.rect(97, 157, 101, 158, 'y')          # handles
    # monitor (left of her), a spreadsheet on screen
    c.rect(30, 114, 58, 134, 'K'); c.rect(32, 116, 56, 132, 'b')
    for y in range(118, 132, 3):
        c.hline(34, 54, y, 'L')
    for x in (40, 47):
        c.vline(x, 118, 131, 'l')
    c.rect(42, 135, 46, 137, 'n'); c.rect(38, 137, 50, 137, 'n')
    # papers (right of her)
    c.rect(90, 131, 108, 137, 'K'); c.rect(91, 131, 107, 136, 'W')
    for y in (133, 135):
        c.hline(92, 106, y, 'w')
    # mug
    c.rect(111, 129, 118, 137, 'K'); c.rect(112, 130, 117, 136, 'W'); c.hline(112, 117, 133, 'B')
    c.rect(119, 131, 120, 134, 'K')
    return c


STATIC = static_art()
DESK = desk_art()
ACC = chibi('bob', 'H', 'V', 'H', glasses=True, face='deadpan', prop='stamp')
STAMP_EVERY, STAMP_DOWN = 1.2, 0.18


def stamps(t):
    """Number of stamps done by t, and whether the stamp is down now (she stamps every 1.2 s while the test runs)."""
    tt = min(t, T_UP) - 0.6
    if tt < 0:
        return 0, False
    n = int(tt // STAMP_EVERY) + 1
    down = (tt % STAMP_EVERY) < STAMP_DOWN and t < T_UP
    return n, down


def art_at(t):
    run = min(t, T_UP)                     # everything freezes at time's up
    c = STATIC.copy()
    # cloud drifting in the window (clipped to the glass)
    cxl = 12 + int((run * 1.1) % 40)
    for (dx, dy, w) in ((0, 0, 9), (2, -2, 5), (-1, 1, 11)):
        for x in range(cxl + dx, cxl + dx + w):
            if 11 <= x <= 47:
                c.px(x, 80 + dy, 'D')
    # clock hands: minute hand fixed at ten past, the second hand ticks once a second
    cx, cy = 102, 80
    for q in range(0, 6):
        c.px(round(cx + q * math.sin(math.pi / 3)), round(cy - q * math.cos(math.pi / 3)), 'K')
    for q in range(0, 4):                  # hour hand at twelve
        c.px(cx, cy - q, 'K')
    ang = (int(run) % 60) * math.pi / 30
    for q in range(0, 9):
        c.px(round(cx + q * math.sin(ang)), round(cy - q * math.cos(ang)), 'R')
    c.px(cx, cy, 'K')
    # the cat flicks its tail every 3.1 s
    if (run % 3.1) < 0.4:
        c.rect(123, 108, 124, 109, 'O'); c.px(125, 107, 'O')
    # 核算员 behind the desk; she dips 1 art px while the stamp is down
    n, down = stamps(t)
    c.blit(ACC, 76 - ACC.w // 2, 148 - ACC.h + (1 if down else 0))
    c.blit(DESK, 0, 0)
    # stamp marks on the top sheet: 0-4, then a fresh sheet
    for i in range(n % 5):
        c.rect(93 + i * 3, 132, 94 + i * 3, 133, 'R')
    # steam from the mug
    for j, ph in enumerate((0.0, 0.75)):
        k = ((run + ph) % 1.5) / 1.5
        y = 127 - int(k * 7)
        c.px(113 + 2 * j + (1 if int(k * 4) % 2 else 0), y, 'D')
    out = Canvas(AW, AH)
    out.blit(c, 0, DY)
    out.rect(0, FLOOR + 3 + DY, AW - 1, AH - 1, 'T')        # floor below what the shift pushed off the page
    for y in range(FLOOR + 3 + DY + 8, AH, 8):
        out.hline(0, AW - 1, y, 't')
    for i, y in enumerate(range(FLOOR + 3 + DY, AH, 8)):
        for x in range((i * 23) % 46 - 46, AW, 46):
            out.vline(x, y, y + 7, 't')
    return out


def page(t, wall):
    """The office at time t with the given wall colour (the wall is the empty art cells)."""
    art = art_at(t).image(scale=S)
    im = Image.new('RGBA', (W, H), wall + (255,))
    im.alpha_composite(art)
    d = ImageDraw.Draw(im)
    # the skirting board: art rows FLOOR..FLOOR+2, where the art is empty
    sk = lerp(SKIRT0, SKIRT1, (wall[0] - WALL0[0]) / (WALL1[0] - WALL0[0]))
    rows = Image.new('RGBA', (W, 3 * S), sk + (255,))
    band = art.crop((0, (FLOOR + DY) * S, W, (FLOOR + DY + 3) * S))
    rows.alpha_composite(band)
    im.paste(rows, (0, (FLOOR + DY) * S))
    return im, d


def say(d, xy, s, size, fill=INK, weight=900, anchor='ma'):
    d.text(xy, s, font=font(size, weight), fill=fill, anchor=anchor)


def frame(t):
    k = change_k(t)
    if t < T_SPLIT:
        im, d = page(t, lerp(WALL0, WALL1, k))
    else:
        a, _ = page(t, WALL0)
        b, _ = page(t, WALL1)
        im = a.copy()
        im.paste(b.crop((W // 2, 0, W, H)), (W // 2, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([W // 2 - 3, 470, W // 2 + 3, (FLOOR + DY) * S], fill=INK)
        say(d, (W // 4, 490), '开头', 52)
        say(d, (3 * W // 4, 490), '第 20 秒', 52)
    if t < T_UP:
        say(d, (W // 2, 200), disp('这 20 秒里，'), 68)
        say(d, (W // 2, 290), '有一样东西会整个变掉', 68)
        say(d, (W // 2, 380), '你能抓到吗？', 68, fill=RED)
        say(d, (W // 2, 488), f'还剩 {math.ceil(T_UP - t)} 秒', 44, fill=GREY, weight=700)
    elif t < T_REW:
        say(d, (W // 2, 240), '时间到', 76)
        say(d, (W // 2, 340), '哪里变了？', 76, fill=RED)
    elif t < T_SPLIT:
        say(d, (W // 2, 290), '倒回去看', 76)
    else:
        say(d, (W // 2, 230), '整面墙换了颜色', 76, fill=RED)
        say(d, (W // 2, 330), disp('变得够慢，就引不起注意'), 56)
    return im.convert('RGB')


def main():
    if '--shots' in sys.argv:
        sd = os.path.join(REPO, 'out', 'changeblind', 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]:
            p = os.path.join(sd, f't{t:06.2f}.png')
            frame(t).save(p)
            print(p)
        return
    out = os.path.join(REPO, 'films', 'changeblind', 'docs', 'test_v1.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    kf = ','.join(f'{x:.3f}' for x in (0.0, T_UP, T_REW, T_SPLIT))
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium',
                           '-x264-params', 'keyint=900:min-keyint=1:scenecut=0', '-force_key_frames', kf,
                           '-c:a', 'aac', out], stdin=subprocess.PIPE)
    for i in range(int(T_END * FPS)):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == '__main__':
    main()
