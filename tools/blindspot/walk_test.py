"""A test clip for the blind spot with the viewer holding still: 核算员 walks slowly right, away from the "+"; with the
right eye on the "+" (left eye closed) at about a hand-span (12-17 cm) he passes 15.8 degrees and vanishes for a
moment, then comes back. Not the film: a check of whether this version works on a real phone.

    ~/envs/research/bin/python tools/blindspot/walk_test.py  -> films/blindspot/docs/walk_test.mp4

Geometry: at 160 px/cm a walk from x 330 to 900 is 180-750 px from the "+" = 1.1-4.7 cm, i.e. 15.8 degrees is crossed
somewhere on the walk for any distance from about 4 cm to 16.7 cm (and up to about 18 cm on a 155 px/cm screen).
"""
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402

FPS, DUR = 30, 18.0
X0, X1, T0, T1 = 330, 900, 3.0, 16.0


def walk_spr(phase):
    spr = film.accountant_spr()
    if phase % 2 == 0:
        return spr
    s2 = spr.copy()
    h = s2.h
    s2.g[h - 6:h - 1, :s2.w // 2] = spr.g[h - 7:h - 2, :s2.w // 2]
    return s2


def frame(t):
    im = Image.new('RGBA', (film.W, film.H), film.WALL + (255,))
    d = film.room(im)
    lit = T0 <= t < T1 and (t - T0) % 1.2 < 0.15
    film.cross(d, lit)
    k = min(1.0, max(0.0, (t - T0) / (T1 - T0)))
    x = X0 + (X1 - X0) * k
    x = film.FIG_S * round(x / film.FIG_S)
    phase = int(t * 4) if T0 <= t < T1 else 0
    film.paste_sprite(im, walk_spr(phase), x, film.FIG_FEET, film.FIG_S)
    film.say(d, (540, 230), '测试版：手机离眼睛一拃远，别动', 50, anchor='ma')
    film.say(d, (110, 520), '① 闭上左眼', 54)
    film.say(d, (110, 602), '② 右眼一直盯住 +', 54)
    film.say(d, (110, 684), '③ 看着 + 别动，他会往右走', 54)
    film.say(d, (110, 766), '走到某处他会消失，再走又出现', 44, weight=700)
    return im.convert('RGB')


def main():
    out = os.path.join(film.REPO, 'films', 'blindspot', 'docs', 'walk_test.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{film.W}x{film.H}',
                           '-r', str(FPS), '-i', '-', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-c:a', 'aac', out], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == '__main__':
    main()
