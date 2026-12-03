"""Covers for 《苏轼把一个月的钱挂上了房梁》: the opening's beam shot rendered at 3:4 and 4:3 by bl_film.py (same scene,
same camera, wider or taller frame), with the title.

    ~/envs/research/bin/python tools/dongpo/covers.py   -> films/dongpo/delivery/cover_3x4.jpg (1080x1440), cover_4x3.jpg (1440x1080)
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402

REPO = film.REPO
OUT = os.path.join(REPO, 'films', 'dongpo', 'delivery')
FRAME = 46            # 1.5 s into the opening shot


def render(w, h, extra=()):
    d = os.path.join(REPO, 'out', 'dongpo', 'film', f'cover_{w}x{h}')
    r = subprocess.run(['blender', '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'bl_film.py'), '--',
                        '--out', d, '--frames', str(FRAME), '--res', f'{w}x{h}', '--samples', '96', *extra], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit('cover render failed')
    return Image.open(os.path.join(d, f'f{FRAME:04d}.png')).convert('RGB')


def title(im, size, y0, gap, x=None, anchor='ma'):
    d = ImageDraw.Draw(im)
    x = im.size[0] // 2 if x is None else x
    d.text((x, y0), '苏轼把一个月的钱', font=film.font(film.SANS, size, 900), fill=film.WHITE, anchor=anchor,
           stroke_width=size // 8, stroke_fill=film.INK)
    d.text((x, y0 + gap), '挂上了房梁', font=film.font(film.SANS, round(size * 1.15), 900), fill=film.GOLD, anchor=anchor,
           stroke_width=size // 7, stroke_fill=film.INK)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    a = title(render(1080, 1440), 96, 120, 130)
    a.save(os.path.join(OUT, 'cover_3x4.jpg'), quality=92)
    # 4:3: wider and lower than the opening's view, him right of centre, the title on the wall to the left
    b = title(render(1440, 1080, ('--aim', '-0.55,-0.55,1.80', '--sensorw', '34')), 84, 560, 116, x=70, anchor='la')
    b.save(os.path.join(OUT, 'cover_4x3.jpg'), quality=92)
    print(os.path.join(OUT, 'cover_3x4.jpg'), os.path.join(OUT, 'cover_4x3.jpg'))


if __name__ == '__main__':
    main()
