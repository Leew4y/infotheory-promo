"""Routes B (HD-2D, full resolution) and C (orthographic, art resolution) through Blender, from the same layers and
the same clock as the flat route A.

    ~/envs/research/bin/python tools/dongpo/route_blender.py B|C [--frames 1,45,90]
      B -> out/dongpo/B/fNNNN.png (1080 x 1920) + metrics.json, films/dongpo/docs/route_B_hd2d.mp4
      C -> out/dongpo/C/raw (lit) and C/off (no light) at 135 x 240; C/fNNNN.png = the art's colours in two light
           steps (shaded 0.78, as drawn), see toon(); films/dongpo/docs/route_C_ortho.mp4
Writes out/dongpo/pose.json first (art.view_top and art.ease01 per frame), which bl_set.py reads.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import art  # noqa: E402
from route_flat import N, encode  # noqa: E402

SHADE = 0.78         # the shaded step (sRGB factor); lit areas keep the drawn colour


def write_pose():
    p = {'view': art.VIEW, 'frames': [{'t': i / art.FPS, 'top': art.view_top(i / art.FPS), 'e': art.ease01(i / art.FPS)}
                                      for i in range(N)]}
    json.dump(p, open(os.path.join(art.OUT, 'pose.json'), 'w'))


def blender(mode, out, lights=True, frames=None):
    cmd = ['blender', '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'bl_set.py'), '--',
           '--mode', mode, '--out', out, '--lights', '1' if lights else '0']
    if frames:
        cmd += ['--frames', frames]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode or 'done' not in r.stdout:
        print(r.stdout[-3000:], r.stderr[-3000:])
        sys.exit(f'blender failed ({mode}, exit {r.returncode})')


def toon(raw_path, off_path):
    """Two-step light on the art's own colours: the unlit render (off, = the drawn art) is the colour, the lit render
    over it the light; below halfway between the shaded step and 1.0 a pixel takes its colour's shaded step, else
    the drawn colour. Same as a constant two-stop ramp in the material, done after the render."""
    raw = np.asarray(Image.open(raw_path).convert('RGB'), np.float32)
    off = np.asarray(Image.open(off_path).convert('RGB'), np.float32)
    light = raw.sum(-1) / np.maximum(off.sum(-1), 1.0)
    shaded = light < (1.0 + SHADE) / 2
    out = np.where(shaded[:, :, None], np.round(off * SHADE), off)
    return Image.fromarray(out.astype(np.uint8), 'RGB')


def main():
    route = sys.argv[1]
    frames = sys.argv[sys.argv.index('--frames') + 1] if '--frames' in sys.argv else None
    write_pose()
    ids = [int(x) for x in frames.split(',')] if frames else list(range(1, N + 1))
    if route == 'B':
        d = os.path.join(art.OUT, 'B')
        blender('hd2d', d, frames=frames)
        if not frames:
            encode([os.path.join(d, f'f{i:04d}.png') for i in ids], os.path.join(art.REPO, 'films', 'dongpo', 'docs', 'route_B_hd2d.mp4'))
    else:
        d = os.path.join(art.OUT, 'C')
        blender('ortho', os.path.join(d, 'raw'), frames=frames)
        blender('ortho', os.path.join(d, 'off'), lights=False, frames=frames)
        for i in ids:
            toon(os.path.join(d, 'raw', f'f{i:04d}.png'), os.path.join(d, 'off', f'f{i:04d}.png')).save(os.path.join(d, f'f{i:04d}.png'))
        if not frames:
            encode([os.path.join(d, f'f{i:04d}.png') for i in ids], os.path.join(art.REPO, 'films', 'dongpo', 'docs', 'route_C_ortho.mp4'))
    print('ok', route, len(ids))


if __name__ == '__main__':
    main()
