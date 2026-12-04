"""Route A, the flat control: the composite art, the view moved up in whole art cells by pose (art.view_top, rounded),
scaled 8x nearest-neighbour. No light beyond what is drawn.

    ~/envs/research/bin/python tools/dongpo/route_flat.py   -> out/dongpo/A/fNNNN.png (135 x 240), films/dongpo/docs/route_A_flat.mp4
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art  # noqa: E402

N = round(art.DUR * art.FPS)


def frames():
    comp = Image.fromarray(art.rgba(art.composite()), 'RGBA').convert('RGB')
    for i in range(N):
        top = round(art.view_top(i / art.FPS))
        yield comp.crop((0, top, art.AW, top + art.VIEW))


def encode(paths, out):
    """PNG frames (any size) -> 1080 x 1920 H.264, nearest-neighbour upscale, 30 fps, silent."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{art.W}x{art.H}',
                           '-r', str(art.FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16',
                           '-preset', 'medium', out], stdin=subprocess.PIPE)
    for p in paths:
        im = Image.open(p).convert('RGB')
        if im.size != (art.W, art.H):
            im = im.resize((art.W, art.H), Image.NEAREST)
        ff.stdin.write(np.asarray(im).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit('ffmpeg failed')
    print(out)


def main():
    d = os.path.join(art.OUT, 'A')
    os.makedirs(d, exist_ok=True)
    paths = []
    for i, im in enumerate(frames()):
        p = os.path.join(d, f'f{i + 1:04d}.png')
        im.save(p)
        paths.append(p)
    encode(paths, os.path.join(art.REPO, 'films', 'dongpo', 'docs', 'route_A_flat.mp4'))


if __name__ == '__main__':
    main()
