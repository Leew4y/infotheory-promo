"""《苏轼把一个月的钱挂上了房梁》 (dongpo): the 3D frames (bl_film.py) with the on-screen lines (timeline.CARDS) and the
music, encoded.

    ~/envs/research/bin/python tools/dongpo/film.py --shots 1.0,10,38 [--src DIR]   -> out/dongpo/shots/
    ~/envs/research/bin/python tools/dongpo/film.py --final [--src DIR]              -> films/dongpo/delivery/dongpo.mp4
    ~/envs/research/bin/python tools/dongpo/film.py --preview --src out/dongpo/film/draft_all  -> out/dongpo/preview.mp4

--src defaults to out/dongpo/film/final (1080 x 1920 renders); a smaller draft is scaled up. text(t) is a pure function
of t. Display lines drop a trailing ，。：；、 (AGENTS.md); the source under the last line is small print.
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
W, H, FPS = 1080, 1920, T.FPS
NF = round(T.DUR * FPS)
SANS = os.path.join(REPO, '.cache', 'fonts', 'NotoSansSC[wght].ttf')
SERIF = os.path.join(REPO, '.cache', 'fonts', 'NotoSerifSC[wght].ttf')
WHITE, INK, GOLD = (255, 252, 244), (29, 24, 30), (255, 206, 92)
PAPER, PAPER_EDGE, SEAL, GREY = (240, 230, 206), (120, 92, 60), (184, 46, 34), (92, 80, 70)
_fonts = {}


def font(path, size, weight):
    k = (path, size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(path, size)
        f.set_variation_by_axes([weight])
        _fonts[k] = f
    return _fonts[k]


def disp(s):
    return s.rstrip('，。：；、')


def appear(t, t0, t1):
    """0 -> 1 over the first 0.18 s of a card, 1 -> 0 over its last 0.12 s."""
    a = min(1.0, max(0.0, (t - t0) / 0.18))
    b = min(1.0, max(0.0, (t1 - t) / 0.12))
    return min(a, b)


def boxes_for(t):
    """Everything drawn at time t, as (kind, text, font, xy, fill, stroke) and card rectangles, for drawing and checks."""
    items = []
    for t0, t1, kind, lines in T.CARDS:
        if not (t0 <= t < t1):
            continue
        k = appear(t, t0, t1)
        dy = round(14 * (1 - k))
        if kind == 'say':
            for i, s in enumerate(lines):
                acc = s.startswith('!')
                s = disp(s.lstrip('!'))
                items.append(('text', s, font(SANS, 72, 900), (W // 2, 200 + i * 104 + dy), GOLD if acc else WHITE, INK, 9, k))
        elif kind == 'quote':
            items.append(('card', None, None, (120, 150 + dy, W - 120, 430 + dy), PAPER, PAPER_EDGE, 4, k))
            items.append(('seal', None, None, (W - 196, 172 + dy, W - 146, 222 + dy), SEAL, None, 0, k))
            items.append(('text', disp(lines[0]), font(SERIF, 70, 800), (W // 2, 205 + dy), INK, None, 0, k))
            items.append(('text', disp(lines[1]), font(SANS, 40, 600), (W // 2, 330 + dy), GREY, None, 0, k))
        elif kind == 'end':
            items.append(('text', disp(lines[0]), font(SERIF, 84, 900), (W // 2, 200 + dy), WHITE, INK, 10, k))
            items.append(('text', lines[1], font(SANS, 38, 700), (W // 2, 330 + dy), WHITE, INK, 6, k))
    return items


def draw_text(im, t):
    items = boxes_for(t)
    if not items:
        return im
    layer = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    alpha = 1.0
    for kind, s, f, xy, fill, stroke, sw, k in items:
        alpha = k
        if kind == 'card':
            d.rounded_rectangle(xy, 18, fill=fill + (236,), outline=stroke + (255,), width=sw)
        elif kind == 'seal':
            d.rectangle(xy, fill=fill + (255,))
        else:
            d.text(xy, s, font=f, fill=fill + (255,), anchor='ma', stroke_width=sw, stroke_fill=(stroke + (255,)) if stroke else None)
    if alpha < 1.0:
        a = layer.getchannel('A').point(lambda v: round(v * alpha))
        layer.putalpha(a)
    out = im.convert('RGBA')
    out.alpha_composite(layer)
    return out.convert('RGB')


def frame(i, src):
    p = os.path.join(src, f'f{i + 1:04d}.png')
    im = Image.open(p).convert('RGB')
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    return draw_text(im, i / FPS)


def main():
    src = sys.argv[sys.argv.index('--src') + 1] if '--src' in sys.argv else os.path.join(REPO, 'out', 'dongpo', 'film', 'final')
    if '--shots' in sys.argv:
        sd = os.path.join(REPO, 'out', 'dongpo', 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]:
            i = min(NF - 1, round(t * FPS))
            p = os.path.join(sd, f'film_t{t:06.2f}.png')
            frame(i, src).save(p)
            print(p)
        return
    final = '--final' in sys.argv
    out = os.path.join(REPO, 'films', 'dongpo', 'delivery', 'dongpo.mp4') if final else os.path.join(REPO, 'out', 'dongpo', 'preview.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    music = os.path.join(REPO, 'out', 'dongpo', 'music.wav')
    kf = ','.join(f'{x:.3f}' for x in T.SHOTS)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-i', music, '-map', '0:v', '-map', '1:a', '-t', f'{T.DUR:.6f}',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17' if final else '23', '-preset', 'medium',
                           '-x264-params', 'keyint=900:min-keyint=1:scenecut=0', '-force_key_frames', kf,
                           '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for i in range(NF):
        ff.stdin.write(frame(i, src).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit('ffmpeg failed')
    print(out)


if __name__ == '__main__':
    main()
