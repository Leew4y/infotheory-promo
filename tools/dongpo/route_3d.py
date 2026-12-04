"""Route D: the beam shot in real 3D (tools/dongpo/bl_3d.py), on the same clock as routes A-C.

    ~/envs/research/bin/python tools/dongpo/route_3d.py [--frames 1,45,90] [-- extra bl_3d.py options]
      -> out/dongpo/D/fNNNN.png (1080 x 1920); without --frames also films/dongpo/docs/route_D_3d.mp4
Draws the scroll's paper (out/dongpo/d3/scroll.png) first: abstract brush marks, not readable text, and a red seal.
"""
import os
import subprocess
import sys
import time

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import art  # noqa: E402
from route_blender import write_pose  # noqa: E402
from route_flat import N, encode  # noqa: E402


def scroll_png(path):
    """Paper on a dark mount, three columns of short brush strokes (deterministic), a red seal. 230 x 550 px."""
    w, h = 230, 550
    im = Image.new('RGB', (w, h), (52, 58, 74))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 26, w - 11, h - 27], fill=(214, 200, 168))
    d.rectangle([18, 44, w - 19, h - 45], fill=(236, 226, 200))
    for col, cx in enumerate((168, 116, 64)):
        y = 70
        k = col * 7 + 3
        while y < h - 90 - col * 60:
            k = (k * 1103515245 + 12345) & 0x7fffffff
            length = 10 + k % 16
            dx = (k >> 8) % 3 - 1
            width = 6 + (k >> 12) % 4
            d.line([(cx - 9 + dx, y), (cx + 9 - dx, y + length * 0.35)], fill=(28, 24, 26), width=width)
            if (k >> 16) % 3 == 0:
                d.line([(cx + dx, y - 4), (cx + dx, y + length)], fill=(28, 24, 26), width=width - 1)
            y += length + 8
    d.rectangle([34, h - 120, 58, h - 96], fill=(178, 40, 32))
    im.save(path)


def main():
    frames = sys.argv[sys.argv.index('--frames') + 1] if '--frames' in sys.argv else None
    extra = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    write_pose()
    d3 = os.path.join(art.OUT, 'd3')
    os.makedirs(d3, exist_ok=True)
    scroll_png(os.path.join(d3, 'scroll.png'))
    out = os.path.join(art.OUT, 'D')
    cmd = ['blender', '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'bl_3d.py'), '--',
           '--out', out] + (['--frames', frames] if frames else []) + extra
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode or 'done d3' not in r.stdout:
        print(r.stdout[-4000:], r.stderr[-4000:])
        sys.exit(f'blender failed (exit {r.returncode})')
    print([ln for ln in r.stdout.splitlines() if ln.startswith('render ')][-1], f'(total {time.time() - t0:.0f} s)')
    if not frames:
        encode([os.path.join(out, f'f{i:04d}.png') for i in range(1, N + 1)],
               os.path.join(art.REPO, 'films', 'dongpo', 'docs', 'route_D_3d.mp4'))


if __name__ == '__main__':
    main()
