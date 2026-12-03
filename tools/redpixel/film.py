"""《这张图里没有一个红色像素》 (redpixel): the film.

A pixel still life under a cyan cast (test_clip.py's scene: the 核算员 behind a table, a plate of three apples, a mug)
in which every pixel's red is below its green and its blue, yet the apples should look red. The 核算员 asks what colour
they are; a magnifier reads out pixels and the count runs to the whole frame (red pixels: 0); everything but the apples
dissolves to a pale card and the same pixels look grey-cyan; the scene comes back; the name of the effect; a dare to
screenshot and zoom; the question for the comments.

The idea is Akiyoshi Kitaoka's (his strawberry images; page colorconstancy6e.html, read 2026-12-02); the scene is ours.
r7's wording follows the definition on David Foster's page (Vision Research 2011). No mechanism is named on screen.

Every colour drawn has R <= min(G, B) - 16: the scene by test_clip.cast, the card, the band, the ink and the magnifier
by their constants (anti-aliased edges mix two such colours, which keeps the margin). check.py checks it on every
rendered frame and on the decoded file.

    ~/envs/research/bin/python tools/redpixel/film.py --shots 0,6,9.4,12,14.5,17.5,20,27,31   -> out/redpixel/shots/
    ~/envs/research/bin/python tools/redpixel/film.py --silent                                 -> out/redpixel/redpixel_silent.mp4
    ~/envs/research/bin/python tools/redpixel/film.py --final                                  -> films/redpixel/delivery/redpixel.mp4
                                                                                                  (needs out/redpixel/master.wav)
REDPIXEL_VARIANT picks the look (VARIANTS below): A, B, C are the cast strengths of the first phone test
(test_clip.VARIANTS); D and E also make the apples' body neutral grey (green and blue set to their mean, red 20 below),
so the apples are less cyan than everything around them. frame(t) is a pure function of t.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_clip as TC  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('redpixel_timeline', os.path.join(HERE, 'timeline.py'))
TL = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(TL)    # tools/changeblind has a timeline.py too
COUNT, DUR, FPS, KEYFRAMES, LOUPE, MASK, NFR = TL.COUNT, TL.DUR, TL.FPS, TL.KEYFRAMES, TL.LOUPE, TL.MASK, TL.NFR
START, SWATCH, UNMASK, end, span, speaking = TL.START, TL.SWATCH, TL.UNMASK, TL.end, TL.span, TL.speaking

REPO = TC.REPO
W, H, S = TC.W, TC.H, TC.S
AW, AH = TC.AW, TC.AH
# (additive cyan, red channel multiplier, neutral apples). The user, 2026-12-02, on C: 「红的，用 C」, then 「但其实没那么红」;
# shown C, D, E (films/redpixel/docs/test_v2.mp4 and stills), they picked E.
VARIANTS = {'A': (*TC.VARIANTS[0], False), 'B': (*TC.VARIANTS[1], False), 'C': (*TC.VARIANTS[2], False),
            'D': (*TC.VARIANTS[2], True), 'E': (0.30, 0.30, True)}
VARIANT = os.environ.get('REDPIXEL_VARIANT', 'E')      # the user's pick, 2026-12-02: 「E」
CAST, NEUTRAL = VARIANTS[VARIANT][:2], VARIANTS[VARIANT][2]
NEUTRAL_MARGIN = 20
CARD = (210, 236, 240)               # the mask card: near white, a little cool (R 26 below G and B)
BAND, BAND_EDGE = (0, 62, 74), (0, 104, 118)
INK, INK_ACC = (190, 252, 255), (110, 240, 255)
RING, GLINT = (0, 52, 80), (200, 255, 255)
SAFE = 16                            # every colour above: R <= min(G, B) - SAFE
for _c in (CARD, BAND, BAND_EDGE, INK, INK_ACC, RING, GLINT):
    assert _c[0] <= min(_c[1], _c[2]) - SAFE, _c


def font(size, weight=900):
    return TC.font(size, weight)


# ---------------------------------------------------------------- the scene, on the art grid

def _neutral(c):
    gb = np.round((c[..., 1] + c[..., 2]) / 2)
    return np.stack([gb - NEUTRAL_MARGIN, gb, gb], -1)


def _look(rgb, body):
    """The cast, then (D, E) the apples' body pixels made neutral grey; body marks them."""
    out = TC.cast(rgb, *CAST)
    if NEUTRAL:
        out[body] = _neutral(out)[body]
    return out


def _body(rgb, am):
    """The apples' body: apple pixels drawn in tones 1-4 (not the highlight, stem or leaf)."""
    tones = np.array(TC.APPLE_T[1:], float)
    return am & (np.abs(rgb[..., None, :] - tones).sum(-1) == 0).any(-1)


def _art(face):
    rgb, am = TC.stilllife(face=face)
    return _look(rgb, _body(rgb, am)).astype(np.uint8), am


ART = {f: _art(f)[0] for f in ('deadpan', 'talk', 'happy')}
AMASK = _art('deadpan')[1]
_T = np.array([TC.APPLE_T], float)
_TONES = [tuple(int(x) for x in c) for c in _look(_T, np.array([[False, True, True, True, True]]))[0]]
_USED = {tuple(c) for c in ART['deadpan'][AMASK].reshape(-1, 3).tolist()}
APPLE_COLOURS = [c for c in _TONES if c in _USED]                 # the apples' tones, light to dark, as drawn

_yy, _xx = np.mgrid[0:AH, 0:AW]
_D = np.hypot(_xx + .5 - 60, (_yy + .5 - 146) * 0.85)   # art px from the apples' middle (slightly wide ellipse)
_DMAX = float(_D.max())
# The card closes in as a stepped (art-grid) ring towards the apples, one edge at a time. A dithered dissolve was tried
# first: under the harsher re-encodes in check.py its fine card/cyan pattern produced the most reddish pixels.

def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def mask_progress(t):
    return 1.0 if MASK[0] <= t < UNMASK[0] else 0.0


def face(t):
    if t >= end('r9'):
        return 'happy'
    return 'talk' if speaking(t) and int(t * 8) % 2 == 0 else 'deadpan'


def art_at(t):
    a = ART[face(t)].copy()
    p = smooth(mask_progress(t))
    if p > 0:
        gone = (_D >= (1 - p) * (_DMAX + 1)) & ~AMASK
        a[gone] = CARD
    return a


def page(a):
    return np.repeat(np.repeat(a, S, 0), S, 1)


# ---------------------------------------------------------------- the band (what is being said)

def band_lines(t):
    """[(text, size, colour)]: the line being said, its second part from where it is spoken; held through pauses."""
    def two(i, a, b, sa=76, sb=76, ca=INK, cb=INK):
        return [(a, sa, ca)] + ([(b, sb, cb)] if t >= span(i, 1)[0] or i == 'r1' else [])
    if t < START['r2']:
        return two('r1', '桌上这盘苹果', '是什么颜色？', cb=INK_ACC)
    if t < START['r3']:
        return two('r2', '红的', '对吧')
    if t < START['r4']:
        return two('r3', '这张图里 没有一个像素是红的', '我一个一个查过了', sa=64)
    if t < START['r5']:
        return two('r4', '把周围全遮住', '只留下苹果')
    if t < START['r6']:
        return two('r5', '其实是灰的', '还有点发青')
    if t < START['r7']:
        return two('r6', '放回去', '又红了', cb=INK_ACC)
    if t < START['r8']:
        second = '灯光换了颜色' if t < span('r7', 2)[0] else '你看到的东西 颜色却尽量不变'
        return [('颜色恒常性', 84, INK_ACC)] + ([(second, 56, INK)] if t >= span('r7', 1)[0] else [])
    if t < START['r9']:
        return two('r8', '不信就截图', '放大苹果 找一个红像素出来', sb=60)
    return two('r9', '你看到的是红', '还是灰？', cb=INK_ACC)


BAND_Y = (150, 440)
_BANDS = {}


def band(lines):
    key = tuple(lines)
    if key not in _BANDS:
        im = Image.new('RGBA', (W, BAND_Y[1] - BAND_Y[0]), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        x0, x1, h = 36, W - 36, im.height
        d.rectangle((x0, 0, x1, h - 1), fill=BAND_EDGE)
        d.rectangle((x0 + 8, 8, x1 - 8, h - 9), fill=BAND)
        for cx, cy in ((x0, 0), (x1 - 7, 0), (x0, h - 8), (x1 - 7, h - 8)):      # pixel corners
            d.rectangle((cx, cy, cx + 7, cy + 7), fill=(0, 0, 0, 0))
        ys = (52, 162) if len(lines) == 2 else (100,)
        if len(lines) == 2 and lines[0][1] >= 84:
            ys = (44, 166)
        for (s, size, col), y in zip(lines, ys):
            d.text((W // 2, y), s, font=font(size), fill=col, anchor='ma')
        _BANDS[key] = im
    return _BANDS[key]


# ---------------------------------------------------------------- the magnifier

R_LENS, MAG = 150, 3
def _stop(acx, acy, tone):
    """Page centre of the apple pixel drawn in this tone nearest the apple's centre (art px), so each stop of the
    magnifier reads a different value."""
    art = ART['deadpan']
    ys, xs = np.nonzero(np.all(art == np.array(tone, np.uint8), axis=-1) & AMASK)
    k = int(np.argmin(np.hypot(xs - acx, ys - acy)))
    return (xs[k] + .5) * S, (ys[k] + .5) * S


PATH = (_stop(80, 147, APPLE_COLOURS[1]), _stop(60, 133, APPLE_COLOURS[3]), _stop(41, 146, APPLE_COLOURS[2]))
# front right apple (light tone), back apple (dark tone), front left apple (middle tone)


def lens_state(t):
    """(centre, scale) of the magnifier, or None. It jumps (cuts) from apple to apple, one stop each, and holds on the
    last while the count runs; it appears and goes by cuts. It used to slide and scale: with look E's neutral grey
    apples the moving lens was where the decoded file and the harsher re-encodes broke the red rule."""
    if LOUPE[0] <= t < LOUPE[1]:
        k = min(len(PATH) - 1, int((t - LOUPE[0]) / LENS_STOP))
        return PATH[k], 1.0
    t8 = span('r8', 1)[0]
    if t8 <= t < end('r8') + .3:
        return PATH[1], 1.0
    return None


LENS_STOP = 1.1                                          # s at each of the first apples


def readout_lines(t, rgb):
    r, g, b = rgb
    top = f'红 {r}   绿 {g}   蓝 {b}'
    if COUNT[0] <= t < COUNT[1]:
        n = int(2073600 * smooth((t - COUNT[0]) / (COUNT[1] - COUNT[0] - .1)))
        return top, f'已查 {n:,} 个像素'
    if COUNT[1] <= t < LOUPE[1]:
        return top, f'全图 {W * H:,} 个像素 · 红的 0 个'
    return top, '红 比绿和蓝都少'


def lens_fill(a, t, art):
    """The magnified pixels inside the lens, written into the page array a."""
    st = lens_state(t)
    if st is None:
        return
    (cx, cy), s = st
    cx, cy = int(round(cx)), int(round(cy))
    r = max(1, int(R_LENS * s))
    x0, x1, y0, y1 = max(0, cx - r), min(W, cx + r), max(0, cy - r), min(H, cy + r)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 < (r - 10) ** 2
    u = (cx + (xx + .5 - cx) / MAG) / S
    v = (cy + (yy + .5 - cy) / MAG) / S
    ui, vi = np.clip(u.astype(int), 0, AW - 1), np.clip(v.astype(int), 0, AH - 1)
    col = art[vi, ui].astype(np.uint8)
    # no grid lines between the magnified pixels: with look E's neutral grey apples, dark teal lines on every pixel edge
    # made the decoded file break the red rule inside the lens (worst margin -11); the 24 px blocks show the pixels
    reg = a[y0:y1, x0:x1]
    reg[inside] = col[inside]


def lens_draw(im, t, art):
    """The lens ring, handle, the centre pixel's square and the readout, drawn on im."""
    st = lens_state(t)
    if st is None:
        return
    (cx, cy), s = st
    cx, cy = int(round(cx)), int(round(cy))
    r = max(1, int(R_LENS * s))
    d = ImageDraw.Draw(im)
    ua, va = int(cx / S), int(cy / S)
    sx0, sy0 = cx + (ua * S - cx) * MAG, cy + (va * S - cy) * MAG
    if s > .95:
        d.rectangle((sx0 - 2, sy0 - 2, sx0 + S * MAG + 1, sy0 + S * MAG + 1), outline=GLINT, width=4)
    if r < 24:
        return
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=RING, width=14)
    d.arc((cx - r + 18, cy - r + 18, cx + r - 18, cy + r - 18), 200, 250, fill=GLINT, width=6)
    hx, hy = cx + int(r * .71), cy + int(r * .71)
    d.line((hx, hy, hx + int(110 * s), hy + int(110 * s)), fill=RING, width=max(1, int(30 * s)))
    if s > .95:
        top, sub = readout_lines(t, tuple(int(x) for x in art[va, ua]))
        bw = 700
        bx0 = min(max(24, cx - bw // 2), W - 24 - bw)
        by1 = cy - r - 24
        by0 = by1 - 150
        d.rectangle((bx0, by0, bx0 + bw, by1), fill=BAND_EDGE)
        d.rectangle((bx0 + 6, by0 + 6, bx0 + bw - 6, by1 - 6), fill=BAND)
        d.text((bx0 + bw // 2, by0 + 22), top, font=font(48), fill=INK, anchor='ma')
        d.text((bx0 + bw // 2, by0 + 88), sub, font=font(38), fill=INK_ACC, anchor='ma')


# ---------------------------------------------------------------- frames

def swatches(d, t):
    """The apples' colours as squares under them on the card, one after another from 「其实是灰的」."""
    if not (SWATCH <= t < UNMASK[0]):
        return
    cols = APPLE_COLOURS
    n, sz, gap = len(cols), 96, 20
    x = W // 2 - (n * sz + (n - 1) * gap) // 2
    for k, c in enumerate(cols):
        if t >= SWATCH + .08 * k:
            d.rectangle((x, 1392, x + sz, 1392 + sz), fill=RING)
            d.rectangle((x + 6, 1398, x + sz - 6, 1392 + sz - 6), fill=tuple(c))
        x += sz + gap


def frame(t):
    art = art_at(t)
    a = page(art)
    lens_fill(a, t, art)
    im = Image.fromarray(a)
    lens_draw(im, t, art)
    swatches(ImageDraw.Draw(im), t)
    im = im.convert('RGBA')
    im.alpha_composite(band(band_lines(t)), (0, BAND_Y[0]))
    return im.convert('RGB')


def main():
    if '--shots' in sys.argv:
        sd = os.path.join(REPO, 'out', 'redpixel', 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]:
            p = os.path.join(sd, f'{VARIANT}_t{t:06.2f}.png')
            frame(t).save(p)
            print(p)
        return
    final = '--final' in sys.argv
    out_dir = os.path.join(REPO, 'films', 'redpixel', 'delivery') if final else os.path.join(REPO, 'out', 'redpixel')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'redpixel.mp4' if final else 'redpixel_silent.mp4')
    audio = ['-i', os.path.join(REPO, 'out', 'redpixel', 'master.wav')] if final else ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo']
    kf = ','.join(f'{x:.3f}' for x in KEYFRAMES)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', *audio, '-map', '0:v', '-map', '1:a', '-t', f'{DUR:.6f}',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '12', '-preset', 'slow',
                           '-force_key_frames', kf,
                           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv',
                           '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out],
                          stdin=subprocess.PIPE)
    worst = 255
    for i in range(NFR):
        im = frame(i / FPS)
        worst = min(worst, TC.red_margin(np.asarray(im)))
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit('ffmpeg failed')
    print(out, f'{os.path.getsize(out) / 1e6:.1f} MB, variant {VARIANT}, rendered red margin {worst}')
    assert worst >= SAFE, worst


if __name__ == '__main__':
    main()
