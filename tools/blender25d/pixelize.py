"""Blender at the art's own resolution: render the 2.5D office (scene.py, any mode) at 135 x 240, with no depth of
field and the narrowest pixel filter, then map every pixel to office.py's palette (each colour also in a shaded and a lit
step, so light still reads) and scale up 8x nearest-neighbour to 1080 x 1920. A test of whether Blender's light and
camera can keep the flat pixel look.

    ~/envs/research/bin/python tools/blender25d/pixelize.py [--voxel] [--frames 1,240 | --all]   -> out/blender25d/pixel/fNNNN.png
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
from px import PAL  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(REPO, 'out', 'blender25d', 'pixel')
ART_W, ART_H, S = 135, 240, 8
STEPS = (0.78, 1.0, 1.12)      # shaded, as drawn, lit


def palette():
    cols = []
    for rgb in PAL.values():
        for k in STEPS:
            cols.append(tuple(min(255, round(c * k)) for c in rgb))
    return np.array(sorted(set(cols)), np.float32)


def quantize(im, pal):
    a = np.asarray(im.convert('RGB'), np.float32)
    d = ((a[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
    return Image.fromarray(pal[d.argmin(-1)].astype(np.uint8), 'RGB')


def main():
    frames = sys.argv[sys.argv.index('--frames') + 1] if '--frames' in sys.argv else '1,240'
    if '--all' in sys.argv:
        frames = ','.join(str(f) for f in range(1, 241))
    raw = os.path.join(OUT, 'raw')
    os.makedirs(raw, exist_ok=True)
    expr = (
        "import bpy\n"
        "sc = bpy.context.scene\n"
        f"sc.render.resolution_x, sc.render.resolution_y = {ART_W}, {ART_H}\n"
        "sc.render.filter_size = 0.0\n"
        "bpy.data.objects['cam'].data.dof.use_dof = False\n"
        "sc.eevee.taa_render_samples = 128\n"
        # the walls show their own colour, unlit: a light gradient on a big flat area turns to noise when mapped
        # to the palette; the floor, the desk and the props keep the light
        "for name in ('wall', 'cream'):\n"
        "    nt = bpy.data.materials[name].node_tree\n"
        "    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')\n"
        "    for l in list(b.inputs['Base Color'].links): nt.links.remove(l)\n"
        "    b.inputs['Base Color'].default_value = (0, 0, 0, 1)\n"
        "    b.inputs['Emission Strength'].default_value = 1.0\n"
        f"for f in ({frames},):\n"
        "    sc.frame_set(f)\n"
        f"    sc.render.filepath = '{raw}/f%04d.png' % f\n"
        "    bpy.ops.render.render(write_still=True)\n"
    )
    mode = ['--voxel'] if '--voxel' in sys.argv else []
    subprocess.run(['blender', '-b', '--factory-startup', '-P', os.path.join(HERE, 'scene.py'), '--', *mode],
                   check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['blender', '-b', '--python-exit-code', '1', os.path.join(REPO, 'out', 'blender25d', 'office.blend'), '--python-expr', expr],
                   check=True, stdout=subprocess.DEVNULL)
    pal = palette()
    for f in frames.split(','):
        src = os.path.join(raw, f'f{int(f):04d}.png')
        q = quantize(Image.open(src), pal)
        out = os.path.join(OUT, f'f{int(f):04d}.png')
        q.resize((ART_W * S, ART_H * S), Image.NEAREST).save(out)
        print(out)


if __name__ == '__main__':
    main()
