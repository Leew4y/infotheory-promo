"""《盯住它 20 秒，停下的瀑布会往上爬》 (waterfall): the film.

The viewer keeps their eyes on a red cross on a pixel waterfall for 20 seconds (timeline.ADAPT_BARS; it was 30 until
the user said that hurt their eyes); then the water stops (the very same frame is held) and the stopped water seems to
creep upwards: the motion aftereffect. The 核算员 stands on a ledge to the left with a stopwatch, outside the water, and
does not move while the water falls. Then: the picture really did not move; why (two lines); the source; the water
falls again with the share line.

The stimulus moves as in test_clip.py's phone test (9 page px per frame, the cross's place), which the user watched on a
phone (2026-12-01: 「Yes, it moved up」, with water_tile). The water was then redrawn twice because the user found it
ugly; the film now uses test_clip.white_tile (mostly white, thin streaks) with scene.front() (boulders down both
edges, lip, foam, mist), and the user saw the illusion in this film on a phone with a 20 s watch (2026-12-02:
「20s会」). What the film says rests on the abstract of Anstis, Verstraten & Mather
1998, The motion aftereffect, Trends in Cognitive Sciences 2(3):111-117 (PMID 21227087, read on Europe PMC): after
viewing flowing water for a while, the rocks beside a waterfall may appear to drift upwards; cells tuned to the
water's direction lose responsiveness, and competition between detector outputs gives a false signal the other way.
The abstract says it is unlikely to be neural fatigue, so the film says 「反应变弱」, never 「累了」.

    ~/envs/research/bin/python tools/waterfall/film.py --shots 0,19.9,21,26,28,31,33  -> out/waterfall/shots/
    ~/envs/research/bin/python tools/waterfall/film.py --silent                        -> out/waterfall/waterfall_silent.mp4
    ~/envs/research/bin/python tools/waterfall/film.py --final                         -> films/waterfall/delivery/waterfall.mp4
                                                                                        (needs out/waterfall/music.wav)
frame(t) is a pure function of t. Display lines (32 px and over) drop a trailing ，。：；、 (AGENTS.md).
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import scene  # noqa: E402
import test_clip as TC  # noqa: E402
from px import PAL, Canvas, chibi, trim  # noqa: E402
from timeline import ADAPT_S, T_STOP, T_STILL, T_WHY, T_WHY2, T_SHARE, DUR, KEYFRAMES  # noqa: E402

REPO = TC.REPO
W, H, FPS, S = TC.W, TC.H, TC.FPS, TC.S
SPEED, CROSS = TC.SPEED, TC.CROSS
WX0, WX1, WY0, WY1 = TC.WX0, TC.WX1, TC.WY0, TC.WY1          # the water, page px (240, 840, 420, 1560)
INK, RED, GOLD, WHITE, GREY = PAL['K'], PAL['R'], (255, 214, 90), (255, 255, 255), (96, 89, 80)
CARD = (504, 1104)                                            # the why card's top and bottom, page px
FOOT = (19, 248)                                              # her feet, art px

N_STOP = round(T_STOP * FPS)                                  # frames 0..N_STOP-1 fall; N_STOP-1 is the held frame
N_SHARE = round(T_SHARE * FPS)


def font(size, weight=900):
    return TC.font(size, weight)


def disp(s):
    return s.rstrip('，。：；、')


# ---------------------------------------------------------------- the 核算员

def stopwatch():
    c = Canvas(9, 11)
    c.rect(3, 0, 5, 0, 'R')
    c.px(4, 1, 'N')
    c.rect(1, 2, 7, 10, 'N'); c.px(1, 2, None); c.px(7, 2, None); c.px(1, 10, None); c.px(7, 10, None)
    c.rect(2, 3, 6, 9, 'W')
    c.vline(4, 4, 6, 'K'); c.px(5, 6, 'K')
    return trim(c).outline()


def accountant_layer(face='deadpan', flash=False, aw=180, ah=320, foot=(19, 248)):
    """The 核算员 (bob, glasses, navy blazer, at twice the usual size) with a stopwatch in her right hand (screen
    right), feet at art (x, y). flash: a small burst by the stopwatch at the moment it is clicked."""
    c = Canvas(aw, ah)
    p = chibi('bob', 'H', 'V', 'H', glasses=True, face=face, k=2)
    x0, y0 = foot[0] - p.w // 2, foot[1] - p.h
    c.blit(p, x0, y0)
    sw = stopwatch()
    sx, sy = x0 + p.w - 7, y0 + round(p.h * .62)
    c.blit(sw, sx, sy)
    if flash:
        for dx, dy in ((-3, -3), (sw.w + 1, -3), (sw.w // 2, -5)):
            c.rect(sx + dx, sy + dy, sx + dx + 1, sy + dy + 1, 'Y')
    return c.image(S)


# ---------------------------------------------------------------- text

def say(d, xy, s, size, fill=WHITE, weight=900, stroke=True):
    if stroke:
        d.text(xy, s, font=font(size, weight), fill=fill, anchor='ma', stroke_width=max(3, size // 9), stroke_fill=INK)
    else:
        d.text(xy, s, font=font(size, weight), fill=fill, anchor='ma')


def cross(d):
    x, y = CROSS
    for w, col in ((14, INK), (8, (230, 40, 40))):
        d.rectangle((x - 30 - w // 2 + 4, y - w // 2, x + 30 + w // 2 - 4, y + w // 2), fill=col)
        d.rectangle((x - w // 2, y - 30 - w // 2 + 4, x + w // 2, y + 30 + w // 2 - 4), fill=col)


BLUE, AMBER = (38, 92, 140), (226, 162, 52)
BAR_FULL = 150                                                # bar height when a side is at its usual strength, px
SHRINK = (T_WHY + .6, T_WHY + 2.0)                            # the down bar shrinks over these seconds


def snap(v, g=6):
    return int(round(v / g) * g)


def down_bar(t):
    """The right panel's 「往下」 bar: full, then it shrinks to 40 % (snapped to the art grid)."""
    k = min(1.0, max(0.0, (t - SHRINK[0]) / (SHRINK[1] - SHRINK[0])))
    k = k * k * (3 - 2 * k)
    return snap(BAR_FULL * (1 - .6 * k))


def arrow(d, cx, cy, up, col, s=48):
    """A blocky arrow, s px tall, pointing up or down."""
    sg = -1 if up else 1
    d.rectangle((cx - s // 6, cy - sg * s // 2, cx + s // 6, cy + sg * s // 6) if not up else
                (cx - s // 6, cy - sg * s // 6, cx + s // 6, cy - sg * s // 2), fill=col)
    tip = cy + sg * s // 2
    d.polygon([(cx - s // 2, cy + sg * s // 12), (cx + s // 2, cy + sg * s // 12), (cx, tip)], fill=col)


def panel(d, cx, title, h_down, h_up, caption, cap_col):
    base = 930
    say(d, (cx, 672), title, 40, INK, stroke=False)
    d.rectangle((cx - 170, base, cx + 170, base + 5), fill=INK)
    for x, h, col in ((cx - 66, h_down, BLUE), (cx + 66, h_up, AMBER)):
        d.rectangle((x - 42, base - h, x + 42, base - 1), fill=INK)
        d.rectangle((x - 36, base - h + 6, x + 36, base - 1), fill=col)
        d.rectangle((x - 36, base - h + 6, x - 24, base - 1), fill=tuple(min(255, c + 40) for c in col))
    arrow(d, cx - 66, base + 40, False, BLUE)
    arrow(d, cx + 66, base + 40, True, AMBER)
    if caption:
        say(d, (cx, 990), caption, 36, cap_col, stroke=False)


def card(d, t):
    """Why: two kinds of cells, one for 「往下动」 and one for 「往上动」; usually equally strong, so a still picture
    stays still; after 20 s of falling water the down side's response has weakened, so the up side wins."""
    x0, x1 = 84, 996
    y0, y1 = CARD
    d.rectangle((x0, y0, x1, y1), fill=INK)
    d.rectangle((x0 + 6, y0 + 6, x1 - 6, y1 - 6), fill=(238, 229, 208))
    d.rectangle((x0 + 12, y0 + 12, x1 - 12, y1 - 12), outline=(210, 196, 166), width=6)
    for cx, cy in ((x0, y0), (x1 - 5, y0), (x0, y1 - 5), (x1 - 5, y1 - 5)):     # pixel corners
        d.rectangle((cx, cy, cx + 5, cy + 5), fill=(0, 0, 0, 0))
    say(d, (W // 2, y0 + 40), '大脑里 管「往下动」和管「往上动」的细胞', 40, INK, stroke=False)
    say(d, (W // 2, y0 + 96), '两边一比 决定你看见它往哪动', 40, INK, stroke=False)
    for y in range(660, 1010, 18):
        d.rectangle((W // 2 - 3, y, W // 2 + 3, y + 8), fill=(210, 196, 166))
    panel(d, 315, '平时', BAR_FULL, BAR_FULL, '一样强 · 不动', INK)
    panel(d, 765, f'盯了 {ADAPT_S} 秒', down_bar(t), BAR_FULL, '「往下」变弱 · 往上爬' if t >= T_WHY2 else None, RED)
    say(d, (W // 2, y1 - 64), '示意图 · 依据 Anstis 等，1998', 32, GREY, weight=500, stroke=False)


def segment(t):
    """(key, top lines, cross shown, card shown, face, flash) for the moment t."""
    if t < T_STOP:
        n = math.ceil(T_STOP - t - 1e-9)
        return (('fall', n), [(f'{ADAPT_S} 秒后 瀑布会停', 64, WHITE), ('停下的水 会往上爬', 72, GOLD),
                              (f'盯住红十字 · 可以眨眼 · 还剩 {n} 秒', 40, WHITE)], True, False, 'deadpan', False)
    if t < T_STILL:
        return (('stop', t < T_STOP + .4), [('停了', 64, WHITE), ('它是不是在往上爬？', 72, GOLD)], True, False, 'deadpan',
                t < T_STOP + .4)
    if t < T_WHY:
        return (('still',), [('画面其实一帧都没动', 64, WHITE), ('可你看见它在往上爬', 72, GOLD)], True, False, 'deadpan', False)
    if t < T_SHARE:
        return (('why', down_bar(t), t >= T_WHY2), [('为什么？', 72, GOLD)], False, True, 'deadpan', False)
    return (('share',), [('发给朋友', 64, WHITE), (f'让 TA 也盯 {ADAPT_S} 秒', 72, GOLD)], True, False, 'happy', False)


def text_layout(lines):
    """Top lines from y 150 down, above the water (which starts at y 420)."""
    out, y = [], 150
    for s, size, fill in lines:
        out.append(((W // 2, y), disp(s), size, fill))
        y += round(size * 1.3)
    return out


_OVER = {}


def overlay(t):
    key, lines, show_cross, show_card, face, flash = segment(t)
    if key not in _OVER:
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        im.alpha_composite(_FRONT)
        im.alpha_composite(accountant_layer(face, flash, foot=FOOT))
        d = ImageDraw.Draw(im)
        for xy, s, size, fill in text_layout(lines):
            say(d, xy, s, size, fill)
        if show_cross:
            cross(d)
        if show_card:
            card(d, t)
        _OVER[key] = im
    return _OVER[key]


# ---------------------------------------------------------------- frames

_BG = scene.scenery(foot=FOOT)
_TILE = TC.white_tile()
_VIG = scene.vignette(W, H)
_BG = (_BG * _VIG).astype(np.uint8)
_VIG_W = _VIG[WY0:WY1, WX0:WX1]
_FRONT = scene.front()


def water_frame_index(i):
    """Which falling frame the water shows at film frame i: 0..N_STOP-1 while it falls, the last one held through the
    stop, then on from there when it falls again."""
    if i < N_STOP:
        return i
    if i < N_SHARE:
        return N_STOP - 1
    return N_STOP - 1 + (i - N_SHARE) + 1


def water(i):
    off = (water_frame_index(i) * SPEED) % _TILE.shape[0]
    rows = (np.arange(WY1 - WY0) - off) % _TILE.shape[0]
    return _TILE[rows]


def frame(t):
    i = round(t * FPS)
    a = _BG.copy()
    a[WY0:WY1, WX0:WX1] = (water(i) * _VIG_W).astype(np.uint8)
    im = Image.fromarray(a).convert('RGBA')
    im.alpha_composite(overlay(t))
    return im.convert('RGB')


def main():
    if '--shots' in sys.argv:
        sd = os.path.join(REPO, 'out', 'waterfall', 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]:
            p = os.path.join(sd, f'film_t{t:06.2f}.png')
            frame(t).save(p)
            print(p)
        return
    final = '--final' in sys.argv
    out_dir = os.path.join(REPO, 'films', 'waterfall', 'delivery') if final else os.path.join(REPO, 'out', 'waterfall')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'waterfall.mp4' if final else 'waterfall_silent.mp4')
    kf = ','.join(f'{x:.3f}' for x in KEYFRAMES)
    audio = ['-i', os.path.join(REPO, 'out', 'waterfall', 'music.wav')] if final else ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo']
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', *audio, '-map', '0:v', '-map', '1:a', '-t', f'{DUR:.6f}',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'slow',
                           '-x264-params', 'keyint=900:min-keyint=1:scenecut=0', '-force_key_frames', kf,
                           '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out],
                          stdin=subprocess.PIPE)
    for i in range(round(DUR * FPS)):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit('ffmpeg failed')
    print(out, f'{os.path.getsize(out) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
