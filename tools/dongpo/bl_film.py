"""Blender side of the 3D film: the room from bl_3d.py, plus a posable Su Shi, the picture fork, the bamboo tube, the
coins; then each frame set from out/dongpo/film/state.json (anim.py) and rendered as a still. Run by film3d.py:

    blender -b --factory-startup --python-exit-code 1 -P tools/dongpo/bl_film.py -- --out DIR
        [--from 1 --to 1331 --step 1] [--scale 100] [--samples 64] [--resume]

Measurements of the figure come from rig.py; anim.py has already placed his arms (shoulder, elbow, hand per side), so
this file only builds the pieces and puts them where the state says.
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_3d as R  # noqa: E402  (builds the room, the strings, the desk, the lights and the camera)
import rig  # noqa: E402

opt = R.opt
OUTD = opt('--out')
ST = json.load(open(os.path.join(R.REPO, 'out', 'dongpo', 'film', 'state.json')))
sc = R.sc
assert abs(R.BEAM_Y - (-0.55)) < 1e-9 and abs(R.PITCH - 0.072) < 1e-9 and abs(R.DESK_Y - (-1.72)) < 1e-9


def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def attach(obs, pivot):
    bpy.context.view_layer.update()
    inv = pivot.matrix_world.inverted()
    for ob in obs:
        ob.parent = pivot
        ob.matrix_parent_inverse = inv


# ---------------------------------------------------------------- Su Shi
SX, SY = rig.SEAT
root = empty('su_root', (SX, SY, 0.0))
upper = empty('su_upper', (0, 0, rig.HIP_SEAT), root)
head = empty('su_head', (0, 0, rig.NECK), upper)
H0 = rig.HIP_SEAT                       # build height of the hip; everything below is placed for the seated pose
HZ = H0 + rig.NECK + rig.HEAD_C          # 1.26
HR = rig.HR

up_parts = [
    R.cyl('torso', 0.25, 0.56, (0, SY, H0 + 0.28), R.ROBE, r2=0.16, verts=40),
    R.cyl('neck', 0.05, 0.08, (0, SY, H0 + 0.56), R.SKIN, verts=16),
    R.box('collar_r', (0.05, 0.02, 0.22), (0.035, SY - 0.186, H0 + 0.445), R.TRIM, bevel=0.005, rot=(0.17, 0.50, 0)),
    R.box('collar_l', (0.05, 0.02, 0.15), (-0.05, SY - 0.182, H0 + 0.47), R.TRIM, bevel=0.005, rot=(0.17, -0.50, 0)),
    R.cyl('belt', 0.215, 0.035, (0, SY, H0 + 0.26), R.mat('sash', (0.12, 0.14, 0.20), rough=0.7), verts=40),
]
for sx in (-1, 1):                       # round shoulders where the sleeves start
    up_parts.append(R.sph(f'shoulder{sx}', 0.062, (sx * 0.17, SY - 0.02, H0 + 0.48), R.ROBE))
attach(up_parts, upper)
skirt = R.cyl('skirt', 0.27, rig.HIP_STAND, (0, SY, rig.HIP_STAND / 2), R.ROBE, r2=0.235, verts=40)   # long robe, standing only
attach([skirt], root)
R.box('stool', (0.42, 0.36, 0.46), (SX, SY + 0.05, 0.23), R.WOOD_DARK, bevel=0.015)


def on_face(dx, dz, out=0.0):
    u = HR ** 2 - dx ** 2 - dz ** 2 / 0.97 ** 2
    return (dx, SY - 0.95 * math.sqrt(max(u, 0.0)) - out, HZ + dz)


hd = [R.sph('head', HR, (0, SY, HZ), R.SKIN, scale=(1.0, 0.95, 0.97)),
      R.sph('hair', HR * 1.02, (0, SY + 0.025, HZ + 0.03), R.HAT, scale=(1.0, 0.95, 0.97))]
EYES, GLINTS, HAPPY, BROWS = {}, {}, {}, {}
GLINT = R.mat('glint', (1, 1, 1), rough=0.2, emit=1.0)
for sx in (-1, 1):
    EYES[sx] = R.sph(f'eye{sx}', 0.021, on_face(sx * 0.058, 0.0, -0.005), R.INK, scale=(0.9, 0.5, 1.4))
    GLINTS[sx] = R.sph(f'glint{sx}', 0.006, on_face(sx * 0.051, 0.014, 0.004), GLINT)
    ex, ey, ez = on_face(sx * 0.058, 0.0, 0.0)
    HAPPY[sx] = [R.box(f'happy{sx}{k}', (0.028, 0.008, 0.008), (ex + k * 0.011, ey - 0.002, ez + 0.004), R.INK, bevel=0.003,
                       rot=(0, k * 0.65, 0)) for k in (-1, 1)]
    BROWS[sx] = R.box(f'brow{sx}', (0.042, 0.012, 0.009), on_face(sx * 0.06, 0.056, 0.002), R.HAT, bevel=0.003)
    hd += [EYES[sx], GLINTS[sx], BROWS[sx]] + HAPPY[sx]
    hd.append(R.sph(f'cheek{sx}', 0.028, on_face(sx * 0.095, -0.045, -0.006), R.CHEEK, scale=(1, 0.35, 0.6)))
    hd.append(R.sph(f'moust{sx}', 0.022, on_face(sx * 0.032, -0.082, 0.002), R.HAT, scale=(1.3, 0.45, 0.30), rot=(0, sx * -0.6, 0)))
bx, by, bz = on_face(0, -0.13, -0.01)
hd.append(R.sph('beard', 0.032, (bx, SY - 0.19, bz - 0.088), R.HAT, scale=(0.72, 0.45, 2.2)))
cz = HZ + HR * 0.97
hd.append(R.frustum('cap_in', 0.22, 0.21, 0.27, 0.25, 0.30, (0, SY + 0.015, cz - 0.06), R.HAT))
hd.append(R.box('cap_out', (0.29, 0.28, 0.15), (0, SY + 0.012, cz), R.HAT, bevel=0.016))
hd.append(R.box('cap_fold', (0.010, 0.008, 0.13), (0, SY - 0.13, cz), R.mat('cap_fold', (0.12, 0.11, 0.13), rough=0.5), bevel=0.003))
SWEAT_M = R.mat('sweat', (0.55, 0.80, 0.98), rough=0.1, emit=0.4)
sweat = R.sph('sweat', 0.018, on_face(0.150, 0.07, 0.012), SWEAT_M, scale=(0.8, 0.6, 1.3))
hd.append(sweat)
attach(hd, head)
EYE_SCALE = {sx: tuple(EYES[sx].scale) for sx in (-1, 1)}
SWEAT_LOC = tuple(sweat.location)

# arms: pieces of unit length placed between the points anim.py gives
ARM = {}
for sx in (-1, 1):
    ARM[sx] = {
        'upper': R.cyl(f'arm_up{sx}', 0.055, 1.0, (0, 0, 0), R.ROBE, verts=24),
        'elbow': R.sph(f'arm_el{sx}', 0.058, (0, 0, 0), R.ROBE),
        'fore': R.cyl(f'arm_fo{sx}', 0.060, 1.0, (0, 0, 0), R.ROBE, r2=0.075, verts=24),
        'hand': R.sph(f'arm_ha{sx}', 0.038, (0, 0, 0), R.SKIN, scale=(1, 1.15, 0.85)),
    }


def seg(ob, a, b):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob.location = (a + b) / 2
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    ob.scale = (1, 1, max(d.length, 1e-4))


# ---------------------------------------------------------------- props
held_brush = [R.cyl('hbrush', 0.006, 0.20, (0, 0, 0.07), R.BAMBOO, verts=12), R.sph('hbrush_tip', 0.010, (0, 0, -0.045), R.INK, scale=(1, 1, 1.7))]
hb = empty('hbrush_pivot', (0, 0, 0))
attach(held_brush, hb)

fork = empty('fork', (0, 0, 0))
FORK_WOOD = R.mat('fork_wood', (0.42, 0.28, 0.14), rough=0.6)
fparts = [R.cyl('fork_shaft', 0.012, rig.FORK_LEN, (0, 0, -rig.FORK_LEN / 2), FORK_WOOD, verts=12),
          R.sph('fork_knot', 0.018, (0, 0, -0.005), FORK_WOOD)]
for sx in (-1, 1):
    fparts.append(R.between(f'fork_prong{sx}', (0, 0, 0), (sx * 0.045, 0, 0.09), 0.008, FORK_WOOD))
    fparts.append(R.sph(f'fork_tipball{sx}', 0.010, (sx * 0.045, 0, 0.09), FORK_WOOD))
attach(fparts, fork)

# the big bamboo tube: open at the top, three nodes
TX, TY = ST['tube']
TT = ST['tube_top']
ro, ri = 0.11, 0.092
prof = [(ri, TT - 0.01), (ro - 0.004, TT), (ro, TT - 0.012)]
for zn in (TT - 0.16, TT - 0.36, 0.06):
    prof += [(ro, zn + 0.02), (ro + 0.006, zn + 0.008), (ro + 0.006, zn - 0.008), (ro, zn - 0.02)]
prof += [(ro, 0.0), (0.0005, 0.0)]
outer = R.lathe('tube_outer', [(r, z) for r, z in prof], R.mat('tube', (0.46, 0.50, 0.20), rough=0.45), seg=32)
outer.location = (TX, TY, 0)
inner = R.lathe('tube_inner', [(ri, TT - 0.01), (ri, 0.05), (0.0005, 0.05)], R.mat('tube_in', (0.30, 0.24, 0.10), rough=0.8), seg=32)
inner.location = (TX, TY, 0)

PILE = [bpy.data.objects.new(f'pile{k}', R.FLAT_ME) for k in range(60)]
TOSS = [bpy.data.objects.new(f'toss{k}', R.FLAT_ME) for k in range(3)]
for ob in PILE + TOSS:
    sc.collection.objects.link(ob)
    ob.hide_render = True

# the written sheet (his rule), shown once he has written it
import bmesh  # noqa: E402
sheet0 = bpy.data.objects['sheet']
me = bpy.data.meshes.new('sheet_w')
bm = bmesh.new()
w2, d2 = 0.15, 0.11
vs = [bm.verts.new(v) for v in ((-w2, -d2, 0), (w2, -d2, 0), (w2, d2, 0), (-w2, d2, 0))]
f = bm.faces.new(vs)
uv = bm.loops.layers.uv.new('UVMap')
for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop[uv].uv = (u, v)
bm.to_mesh(me)
bm.free()
sheet_w = bpy.data.objects.new('sheet_w', me)
sc.collection.objects.link(sheet_w)
me.materials.append(R.image_mat('sheet_w', os.path.join(R.REPO, 'out', 'dongpo', 'film', 'rule_sheet.png'), rough=0.9))
sheet_w.location = sheet0.location + Vector((0, 0, 0.0015))
sheet_w.rotation_euler = sheet0.rotation_euler
lying_brush = bpy.data.objects['brush']

# strings: their parts, for hiding
STR_PARTS = {i: [c for c in R.strings[i].children] for i in range(30)}
STR_HOME = [tuple(p.location) for p in R.strings]
BANDS = [bpy.data.objects[f'band{i}'] for i in range(30)]

# light levels to scale for the days montage
SUN0, WIN0, WORLD0 = R.sd.energy, R.wd.energy, R.bg.inputs['Strength'].default_value
PAPER_BSDF = next(n for n in R.PAPER_WIN.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
PAPER0 = PAPER_BSDF.inputs['Emission Strength'].default_value


def apply(s):
    t = s['t']
    # camera
    c = dict(s['cam'])
    if opt('--aim'):                               # covers: look somewhere else from the same place
        c['aim'] = [float(v) for v in opt('--aim').split(',')]
    R.cam.location = c['cam']
    d = (Vector(c['aim']) - Vector(c['cam']))
    R.cam.rotation_mode = 'QUATERNION'
    R.cam.rotation_quaternion = d.normalized().to_track_quat('-Z', 'Y')
    R.cd.lens = c['lens']
    R.cd.dof.focus_distance = d.length
    R.cd.dof.aperture_fstop = c['fstop']
    # figure
    g = s['fig']
    root.location = (g['root'][0], g['root'][1], 0.0)
    root.rotation_euler = (0, 0, g['yaw'])
    upper.location = (0, 0, g['hip'])
    upper.rotation_euler = (g['lean'], 0, 0)
    head.rotation_euler = (-g['head'][0], g['head'][2], g['head'][1])
    skirt.hide_render = not g['standing']
    for sx in (-1, 1):
        sp, el, ha = g['arms'][str(sx)]
        a = ARM[sx]
        seg(a['upper'], sp, el)
        a['elbow'].location = el
        seg(a['fore'], el, ha)
        a['hand'].location = ha
        open_ = g['eyes'] in ('open', 'wide')
        k = 1.2 if g['eyes'] == 'wide' else 1.0
        bs = EYE_SCALE[sx]
        EYES[sx].scale = (bs[0] * k, bs[1], bs[2] * k * max(g['blink'], 0.08))
        EYES[sx].hide_render = not open_
        GLINTS[sx].hide_render = not open_ or g['blink'] < 0.5
        for hb_ in HAPPY[sx]:
            hb_.hide_render = open_
        BROWS[sx].rotation_euler = (0, sx * g['brows'], 0)
    if g['sweat'] is None:
        sweat.hide_render = True
    else:
        sweat.hide_render = False
        k = g['sweat']
        sweat.location = (SWEAT_LOC[0], SWEAT_LOC[1], SWEAT_LOC[2] - 0.07 * k)
        sweat.scale = tuple(v * (1.0 - 0.6 * max(0.0, k - 0.7) / 0.3) for v in (0.8, 0.6, 1.3))
    # brush
    hb.hide_render = not s['brush_held']
    for p in held_brush:
        p.hide_render = not s['brush_held']
    hb.location = g['arms']['-1'][2]               # in his right hand (screen left)
    lying_brush.hide_render = s['brush_held']
    sheet_w.hide_render = not s['sheet_written']
    # fork
    fk = None if '--nofork' in sys.argv else s['fork']
    for p in fparts:
        p.hide_render = fk is None
    if fk:
        fork.location = fk['c']
        fork.rotation_mode = 'QUATERNION'
        fork.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(fk['d']))
    # strings
    for i, st in enumerate(s['strings']):
        piv = R.strings[i]
        for p in STR_PARTS[i]:
            p.hide_render = not st['show'] or st['scale'] < 0.02
        BANDS[i].hide_render = not st['band']
        piv.scale = (1, 1, max(st['scale'], 0.02))
        if st['pos'] is not None:
            piv.location = st['pos']
            piv.rotation_euler = (0.0, 0.0, 0.0)
        else:
            piv.location = STR_HOME[i]
            piv.rotation_euler = (0.035 * math.sin(2 * math.pi * (0.45 * t + i * 0.137)),
                                  0.02 * math.sin(2 * math.pi * (0.31 * t + i * 0.29)), 0)
    # coins
    for k, ob in enumerate(PILE):
        if k < len(s['pile']):
            x, y, z, rx, ry, rz = s['pile'][k]
            ob.location, ob.rotation_euler, ob.hide_render = (x, y, z), (rx, ry, rz), False
        else:
            ob.hide_render = True
    for k, ob in enumerate(TOSS):
        if k < len(s['toss']):
            x, y, z, rx, ry, rz = s['toss'][k]
            ob.location, ob.rotation_euler, ob.hide_render = (x, y, z), (rx, ry, rz), False
        else:
            ob.hide_render = True
    # light
    m = s['light']
    R.sd.energy = SUN0 * m
    R.wd.energy = WIN0 * m
    R.bg.inputs['Strength'].default_value = WORLD0 * (0.45 + 0.55 * m)
    PAPER_BSDF.inputs['Emission Strength'].default_value = PAPER0 * m


sc.render.resolution_percentage = int(opt('--scale', '100'))
if opt('--res'):                                   # covers: the same shot in another frame shape
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in opt('--res').split('x'))
    if sc.render.resolution_x > sc.render.resolution_y:
        R.cd.sensor_fit = 'HORIZONTAL'
        R.cd.sensor_width = float(opt('--sensorw', '34'))
os.makedirs(OUTD, exist_ok=True)
f0, f1, step = int(opt('--from', '1')), int(opt('--to', str(ST['n']))), int(opt('--step', '1'))
resume = '--resume' in sys.argv
t0 = time.time()
n = 0
todo = [int(x) for x in opt('--frames').split(',')] if opt('--frames') else range(f0, f1 + 1, step)
for fi in todo:
    path = os.path.join(OUTD, f'f{fi:04d}.png')
    if resume and os.path.exists(path):
        continue
    apply(ST['frames'][fi - 1])
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    n += 1
print(f'render {n} frames in {time.time() - t0:.1f} s', flush=True)
if opt('--blend'):
    bpy.ops.wm.save_as_mainfile(filepath=opt('--blend'))
print('done film', flush=True)
