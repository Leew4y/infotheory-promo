"""Second phone test for redpixel: the film's own frames in three looks, so the user can compare how red the apples look.

    ~/envs/research/bin/python tools/redpixel/compare_clip.py [C,D,E]   -> films/redpixel/docs/test_v2.mp4

For each look (film.VARIANTS): 5 s of the scene (the opening question), 2.5 s of the apples alone on the card, 2.5 s
of the scene again; a large letter in the corner. C is the first draft; D is C with the apples' body made neutral grey;
E has a stronger cyan cast and neutral grey apples. Every frame is checked: red at most min(G, B) - 16.
"""
import importlib.util
import os
import subprocess
import sys

import numpy as np
from PIL import ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SEG = (5.0, 2.5, 2.5)


def load(v):
    os.environ['REDPIXEL_VARIANT'] = v
    spec = importlib.util.spec_from_file_location(f'redpixel_film_{v}', os.path.join(HERE, 'film.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tag(F, im, v):
    d = ImageDraw.Draw(im)
    x0, y0 = F.W - 250, F.H - 330
    d.rectangle((x0, y0, x0 + 200, y0 + 200), fill=F.BAND_EDGE)
    d.rectangle((x0 + 8, y0 + 8, x0 + 192, y0 + 192), fill=F.BAND)
    d.text((x0 + 100, y0 + 28), v, font=F.font(140), fill=F.INK_ACC, anchor='ma')
    return im


def main():
    looks = (sys.argv[1] if len(sys.argv) > 1 else 'C,D,E').split(',')
    films = {v: load(v) for v in looks}
    F0 = films[looks[0]]
    out = os.path.join(F0.REPO, 'films', 'redpixel', 'docs', 'test_v2.mp4')
    stills = {v: [tag(F, F.frame(t), v) for t in (2.0, F.START['r5'] + .5)] for v, F in films.items()}
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{F0.W}x{F0.H}',
                           '-r', '30', '-i', '-', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium',
                           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:a', 'aac', out], stdin=subprocess.PIPE)
    worst = 255
    for v in looks:
        for k, dur in zip((0, 1, 0), SEG):
            im = stills[v][k]
            worst = min(worst, F0.TC.red_margin(np.asarray(im)))
            b = im.tobytes()
            for _ in range(round(dur * 30)):
                ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    assert worst >= 16, worst
    sd = os.path.join(F0.REPO, 'out', 'redpixel', 'test2')
    os.makedirs(sd, exist_ok=True)
    for v in looks:
        stills[v][0].save(os.path.join(sd, f'{v}_scene.png'))
        stills[v][1].save(os.path.join(sd, f'{v}_mask.png'))
    print(out, f'{os.path.getsize(out) / 1e6:.2f} MB, rendered margin {worst}')


if __name__ == '__main__':
    main()
