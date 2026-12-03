"""Route D: Su Shi's room as a real 3D model (no pixel layers), built from primitives by code, for the same beam shot
and the same clock as routes A-C. Run by route_3d.py, not by hand:

    blender -b --factory-startup --python-exit-code 1 -P tools/dongpo/bl_3d.py -- --out DIR [--frames 1,45,90] [--samples 64]

Imported by bl_film.py, it builds the room, the strings, the desk, the light and the camera only; run as a script
it also builds the seated figure and renders the sample. Units are metres. The back wall's face is the plane y = 0, the floor z = 0; the camera looks along +y. Nothing is
downloaded: every mesh is a box, cylinder, cone, sphere or a lathe profile made here; the scroll's paper is a PNG drawn
by route_3d.py (Blender's Python has no PIL). The camera is set per frame from out/dongpo/pose.json (e = 0 on the desk,
1 on the beam) and each frame is rendered as a still.
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:]
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731
OUTD = opt('--out')
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
D3 = os.path.join(REPO, 'out', 'dongpo', 'd3')
pose = json.load(open(os.path.join(REPO, 'out', 'dongpo', 'pose.json')))
FPS = 30

ROOM_W, ROOM_H, ROOM_D = 3.1, 3.4, 6.0         # x from -1.55 to 1.55; ceiling at 3.4; floor runs to y = -6
BEAM_Y, BEAM_Z, BEAM_H, BEAM_T = -0.55, 2.78, 0.24, 0.20   # beam centre line, its height and thickness
N_STRINGS, PITCH = 30, 0.072
DESK_Y, DESK_TOP = -1.72, 0.80
MAN_Y = -1.25

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.eevee.taa_render_samples = int(opt('--samples', '64'))
for attr, val in (('use_shadows', True), ('use_raytracing', True), ('use_volumetric_shadows', True),
                  ('volumetric_samples', 64), ('volumetric_tile_size', '4'), ('volumetric_end', 12.0),
                  ('shadow_ray_count', 2), ('shadow_step_count', 8)):
    if hasattr(sc.eevee, attr):
        try:
            setattr(sc.eevee, attr, val)
        except (TypeError, ValueError):
            pass
if hasattr(sc.eevee, 'ray_tracing_options'):
    sc.eevee.ray_tracing_options.resolution_scale = '1'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast', 'None'):
    try:
        sc.view_settings.look = look
        break
    except TypeError:
        continue
print('look', sc.view_settings.view_transform, sc.view_settings.look, flush=True)

world = bpy.data.worlds.new('world')
sc.world = world
if world.node_tree is None:
    world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.42, 0.50, 0.66, 1)      # cool dawn sky
bg.inputs['Strength'].default_value = float(opt('--amb', '0.35'))


# ---------------------------------------------------------------- materials

def tree(m):
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return nt


def mat(name, rgb, rough=0.75, metal=0.0, emit=0.0, spec=0.3):
    m = bpy.data.materials.new(name)
    nt = tree(m)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = spec
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1)
        b.inputs['Emission Strength'].default_value = emit
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    return m


def ramp_mat(name, tex_node, c0, c1, rough=0.6, scale=(1, 1, 1), rot=(0, 0, 0), setup=None, bump=0.0):
    """Base colour from a procedural texture through a two-stop colour ramp (c0 -> c1), object coordinates."""
    m = bpy.data.materials.new(name)
    nt = tree(m)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.3
    co = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale
    mp.inputs['Rotation'].default_value = rot
    tx = nt.nodes.new(tex_node)
    if setup:
        setup(tx)
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (*c0, 1)
    cr.color_ramp.elements[1].color = (*c1, 1)
    nt.links.new(co.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], tx.inputs['Vector'])
    fac = tx.outputs['Fac'] if 'Fac' in tx.outputs else tx.outputs[0]
    nt.links.new(fac, cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    if bump:
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        nt.links.new(fac, bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    return m


def noise_setup(scale, detail=4.0):
    def f(tx):
        tx.inputs['Scale'].default_value = scale
        tx.inputs['Detail'].default_value = detail
    return f


def image_mat(name, path, rough=0.8, emit=0.0):
    m = bpy.data.materials.new(name)
    nt = tree(m)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Roughness'].default_value = rough
    tx = nt.nodes.new('ShaderNodeTexImage')
    tx.image = bpy.data.images.load(path)
    nt.links.new(tx.outputs['Color'], b.inputs['Base Color'])
    if emit:
        nt.links.new(tx.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = emit
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    return m


WOOD_DARK = ramp_mat('wood_dark', 'ShaderNodeTexNoise', (0.13, 0.065, 0.035), (0.22, 0.12, 0.065), rough=0.55,
                     scale=(1, 1, 14), setup=noise_setup(6.0), bump=0.15)
WOOD = ramp_mat('wood', 'ShaderNodeTexNoise', (0.24, 0.13, 0.065), (0.36, 0.21, 0.11), rough=0.7,
                scale=(14, 1, 1), setup=noise_setup(5.0), bump=0.1)
WOOD_BEAM = ramp_mat('wood_beam', 'ShaderNodeTexNoise', (0.20, 0.11, 0.055), (0.32, 0.19, 0.10), rough=0.75,
                     scale=(1, 12, 12), setup=noise_setup(4.0), bump=0.2)
LACQUER = ramp_mat('lacquer', 'ShaderNodeTexNoise', (0.22, 0.06, 0.04), (0.30, 0.09, 0.05), rough=0.32,
                   scale=(1, 1, 10), setup=noise_setup(8.0))
PLASTER = ramp_mat('plaster', 'ShaderNodeTexNoise', (0.74, 0.66, 0.53), (0.84, 0.77, 0.64), rough=0.95,
                   setup=noise_setup(9.0, 6.0), bump=0.03)


def planks(tx):
    tx.offset = 0.5
    tx.inputs['Scale'].default_value = 1.0
    tx.inputs['Mortar Size'].default_value = 0.006
    tx.inputs['Brick Width'].default_value = 1.3
    tx.inputs['Row Height'].default_value = 0.16
    tx.inputs['Color1'].default_value = (0.30, 0.18, 0.10, 1)
    tx.inputs['Color2'].default_value = (0.36, 0.22, 0.12, 1)
    tx.inputs['Mortar'].default_value = (0.08, 0.05, 0.03, 1)


FLOOR_M = bpy.data.materials.new('floor')
_nt = tree(FLOOR_M)
_out = _nt.nodes.new('ShaderNodeOutputMaterial')
_b = _nt.nodes.new('ShaderNodeBsdfPrincipled')
_b.inputs['Roughness'].default_value = 0.55
_co = _nt.nodes.new('ShaderNodeTexCoord')
_mp = _nt.nodes.new('ShaderNodeMapping')
_mp.inputs['Rotation'].default_value = (0, 0, math.pi / 2)
_br = _nt.nodes.new('ShaderNodeTexBrick')
planks(_br)
_nt.links.new(_co.outputs['Object'], _mp.inputs['Vector'])
_nt.links.new(_mp.outputs['Vector'], _br.inputs['Vector'])
_nt.links.new(_br.outputs['Color'], _b.inputs['Base Color'])
_nt.links.new(_b.outputs['BSDF'], _out.inputs['Surface'])

COPPER = mat('copper', (0.72, 0.45, 0.22), rough=0.45, metal=0.7)
CORD = mat('cord', (0.30, 0.20, 0.12), rough=0.9)
ROBE = mat('robe', (0.30, 0.37, 0.48), rough=0.85)
INNER = mat('inner', (0.88, 0.85, 0.78), rough=0.85)
TRIM = mat('trim', (0.88, 0.85, 0.78), rough=0.8)
SKIN = mat('skin', (0.92, 0.66, 0.50), rough=0.6, spec=0.2)
CHEEK = mat('cheek', (0.95, 0.48, 0.42), rough=0.7)
INK = mat('ink', (0.025, 0.022, 0.03), rough=0.35)
HAT = mat('hat', (0.045, 0.04, 0.05), rough=0.45)
BOOK = mat('book', (0.10, 0.16, 0.33), rough=0.8)
PAGES = mat('pages', (0.86, 0.80, 0.66), rough=0.9)
STONE = mat('stone', (0.08, 0.08, 0.09), rough=0.4)
BAMBOO = mat('bamboo', (0.55, 0.42, 0.20), rough=0.6)
PAPER_WIN = mat('paper_win', (1.0, 0.80, 0.52), rough=0.9, emit=2.2)
CLAY = mat('clay', (0.45, 0.25, 0.14), rough=0.7)


# ---------------------------------------------------------------- geometry helpers

def finish(ob, m, bevel=0.0, smooth=False, seg=2):
    ob.data.materials.append(m)
    if bevel:
        bv = ob.modifiers.new('bevel', 'BEVEL')
        bv.width = bevel
        bv.segments = seg
        bv.limit_method = 'ANGLE'
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


def box(name, size, loc, m, bevel=0.006, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, m, bevel)


def cyl(name, r, depth, loc, m, rot=(0, 0, 0), r2=None, verts=32, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    finish(ob, m, bevel)
    for p in ob.data.polygons:                 # smooth sides, flat caps
        p.use_smooth = abs(p.normal.z) < 0.9
    return ob


def sph(name, r, loc, m, scale=(1, 1, 1), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=r, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    return finish(ob, m, smooth=True)


def between(name, a, b, r, m, r2=None):
    """A cylinder (or cone, r at a, r2 at b) from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, r, d.length, (a + b) / 2, m, r2=r2)       # a cone's radius1 is at its -z end: local +z points a -> b
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    return ob


def frustum(name, w0, d0, w1, d1, h, base, m, bevel=0.014):
    """A box w0 x d0 at the bottom (z = base z), w1 x d1 at the top, h tall."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        top_ = v.co.z > 0
        v.co.x *= (w1 if top_ else w0)
        v.co.y *= (d1 if top_ else d0)
        v.co.z = (v.co.z + 0.5) * h
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.location = base
    return finish(ob, m, bevel)


def lathe(name, prof, m, seg=20):
    """A surface of revolution about z from a list of (radius, z), top to bottom, capped."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))
              for k in range(seg)] for r, z in prof]
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return ob


# ---------------------------------------------------------------- the room
hw = ROOM_W / 2
box('back_wall', (ROOM_W + 0.4, 0.12, ROOM_H), (0, 0.06, ROOM_H / 2), PLASTER, bevel=0)
box('floor', (ROOM_W + 0.4, ROOM_D, 0.1), (0, -ROOM_D / 2, -0.05), FLOOR_M, bevel=0)
for sx in (-1, 1):
    w = box(f'side{sx}', (0.12, ROOM_D, ROOM_H), (sx * (hw + 0.06), -ROOM_D / 2, ROOM_H / 2), PLASTER, bevel=0)
    w.visible_shadow = False                     # the sun comes in from the open front and above
ceil = box('ceiling', (ROOM_W + 0.4, ROOM_D, 0.06), (0, -ROOM_D / 2, ROOM_H + 0.03), WOOD, bevel=0)
ceil.visible_shadow = False
for i, x in enumerate([-hw + 0.12 + 0.3 * k for k in range(int(ROOM_W / 0.3) + 1)]):
    r = box(f'rafter{i}', (0.09, ROOM_D, 0.12), (x, -ROOM_D / 2, ROOM_H - 0.06), WOOD_DARK, bevel=0.01)
    r.visible_shadow = False
# skirting and the wall plate under the ceiling
box('skirting', (ROOM_W, 0.03, 0.12), (0, -0.015, 0.06), WOOD_DARK, bevel=0.004)
box('wall_plate', (ROOM_W, 0.16, 0.18), (0, -0.08, ROOM_H - 0.21), WOOD_DARK, bevel=0.01)

# the beam on two posts, the thirty strings under it
box('beam', (ROOM_W, BEAM_T, BEAM_H), (0, BEAM_Y, BEAM_Z), WOOD_BEAM, bevel=0.015)
for sx in (-1, 1):
    box(f'post{sx}', (0.18, 0.18, ROOM_H), (sx * (hw - 0.14), BEAM_Y, ROOM_H / 2), WOOD_BEAM, bevel=0.012)

COINS, CP, CR = 40, 0.0062, 0.026    # coins drawn per string (a string held 150), stack pitch, radius (enlarged to read)


def coin_solid(r, hole, t, n=28):
    """A cash coin lying flat: round, a square hole, thickness t (top and bottom annuli joined at both rims)."""
    bm = bmesh.new()
    rims = []
    for z in (t / 2, -t / 2):
        outer, inner = [], []
        for k in range(n):
            a = 2 * math.pi * k / n + math.pi / 4
            c, s_ = math.cos(a), math.sin(a)
            m_ = max(abs(c), abs(s_))
            outer.append(bm.verts.new((r * c, r * s_, z)))
            inner.append(bm.verts.new((hole * c / m_, hole * s_ / m_, z)))
        rims.append((outer, inner))
    (o0, i0), (o1, i1) = rims
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((o0[k], o0[j], i0[j], i0[k]))
        bm.faces.new((o1[k], i1[k], i1[j], o1[j]))
        bm.faces.new((o0[k], o1[k], o1[j], o0[j]))
        bm.faces.new((i0[k], i0[j], i1[j], i1[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('coin_flat')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(COPPER)
    return me


FLAT_ME = coin_solid(CR, 0.007, 0.0052)


def coin_mesh(r=0.031, hole=0.0085, t=0.004, n=32):
    """A cash coin: a disc with a square hole, as an annulus between a circle and a square, then thickened."""
    bm = bmesh.new()
    outer, inner = [], []
    for k in range(n):
        a = 2 * math.pi * k / n + math.pi / 4
        outer.append(bm.verts.new((r * math.cos(a), 0, r * math.sin(a))))
        c, s_ = math.cos(a), math.sin(a)
        m_ = max(abs(c), abs(s_))
        inner.append(bm.verts.new((hole * c / m_, 0, hole * s_ / m_)))
    for k in range(n):
        bm.faces.new((outer[k], outer[(k + 1) % n], inner[(k + 1) % n], inner[k]))
    me = bpy.data.meshes.new('coin')
    bm.to_mesh(me)
    bm.free()
    return me


COIN_ME = coin_mesh()

CORD_LEN = 0.07
STR_TOP = BEAM_Z - BEAM_H / 2
strings = []
x0 = -PITCH * (N_STRINGS - 1) / 2
for i in range(N_STRINGS):
    x = x0 + PITCH * i
    piv = bpy.data.objects.new(f'string{i}', None)
    sc.collection.objects.link(piv)
    piv.location = (x, BEAM_Y, STR_TOP)
    # the loop over the beam (a thin band on its front face) and the cord down to the coins
    band = box(f'band{i}', (0.012, BEAM_T + 0.012, 0.012), (x, BEAM_Y, STR_TOP + 0.004), CORD, bevel=0.003)
    cord = cyl(f'cord{i}', 0.0035, CORD_LEN, (x, BEAM_Y, STR_TOP - CORD_LEN / 2), CORD, verts=8)
    stack = []
    for k in range(COINS):
        h = (i * 131 + k * 71) % 97 / 97.0
        g = (i * 37 + k * 113) % 89 / 89.0
        cn = bpy.data.objects.new(f'c{i}_{k}', FLAT_ME)
        sc.collection.objects.link(cn)
        cn.location = (x + (h - 0.5) * 0.004, BEAM_Y + (g - 0.5) * 0.004, STR_TOP - CORD_LEN - (k + 0.5) * CP)
        cn.rotation_euler = ((g - 0.5) * 0.10, (h - 0.5) * 0.10, h * 6.28)
        stack.append(cn)
    knot = sph(f'knot{i}', 0.008, (x, BEAM_Y, STR_TOP - CORD_LEN - COINS * CP - 0.008), CORD)
    tail = cyl(f'tail{i}', 0.003, 0.03, (x, BEAM_Y, STR_TOP - CORD_LEN - COINS * CP - 0.025), CORD, verts=8)
    coin = bpy.data.objects.new(f'coin{i}', COIN_ME)
    sc.collection.objects.link(coin)
    coin.location = (x, BEAM_Y - 0.004, STR_TOP - CORD_LEN - COINS * CP - 0.062)
    coin.rotation_euler = (0, 0, 0.25 * math.sin(i * 1.7))
    sol = coin.modifiers.new('thick', 'SOLIDIFY')
    sol.thickness = 0.004
    bv = coin.modifiers.new('bevel', 'BEVEL')
    bv.width = 0.0012
    bv.segments = 2
    if not COIN_ME.materials:
        COIN_ME.materials.append(COPPER)
    for part in [cord, knot, tail, coin] + stack:      # the pivot has no rotation yet: local = world - pivot
        loc = part.location.copy()
        part.parent = piv
        part.location = loc - piv.location
    strings.append(piv)

# the back wall: a paper window (left), a hanging scroll (right)
WX0, WX1, WZ0, WZ1 = -1.00, -0.22, 1.22, 2.18
box('win_paper', (WX1 - WX0, 0.01, WZ1 - WZ0), ((WX0 + WX1) / 2, -0.004, (WZ0 + WZ1) / 2), PAPER_WIN, bevel=0)
fr = 0.05
for nm, s, l in (('win_top', (WX1 - WX0 + 2 * fr, 0.06, fr), ((WX0 + WX1) / 2, -0.03, WZ1 + fr / 2)),
                 ('win_bot', (WX1 - WX0 + 2 * fr + 0.08, 0.09, fr), ((WX0 + WX1) / 2, -0.045, WZ0 - fr / 2)),
                 ('win_l', (fr, 0.06, WZ1 - WZ0), (WX0 - fr / 2, -0.03, (WZ0 + WZ1) / 2)),
                 ('win_r', (fr, 0.06, WZ1 - WZ0), (WX1 + fr / 2, -0.03, (WZ0 + WZ1) / 2))):
    box(nm, s, l, WOOD_DARK, bevel=0.006)
nx, nz = 5, 6
for k in range(1, nx):
    x = WX0 + (WX1 - WX0) * k / nx
    box(f'mull_v{k}', (0.018, 0.03, WZ1 - WZ0), (x, -0.02, (WZ0 + WZ1) / 2), WOOD_DARK, bevel=0.002)
for k in range(1, nz):
    z = WZ0 + (WZ1 - WZ0) * k / nz
    box(f'mull_h{k}', (WX1 - WX0, 0.03, 0.018), ((WX0 + WX1) / 2, -0.02, z), WOOD_DARK, bevel=0.002)

SX0, SX1, SZ0, SZ1 = 0.40, 0.86, 1.20, 2.30
scroll_png = os.path.join(D3, 'scroll.png')
plane_me = bpy.data.meshes.new('scroll_me')
bm = bmesh.new()
vs = [bm.verts.new(v) for v in ((SX0, -0.012, SZ0), (SX1, -0.012, SZ0), (SX1, -0.012, SZ1), (SX0, -0.012, SZ1))]
f = bm.faces.new(vs)
uv = bm.loops.layers.uv.new('UVMap')
for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop[uv].uv = (u, v)
bm.to_mesh(plane_me)
bm.free()
scroll = bpy.data.objects.new('scroll', plane_me)
sc.collection.objects.link(scroll)
plane_me.materials.append(image_mat('scroll', scroll_png, rough=0.85))
for nm, z in (('rod_top', SZ1 + 0.012), ('rod_bot', SZ0 - 0.015)):
    cyl(nm, 0.012 if nm == 'rod_top' else 0.016, SX1 - SX0 + (0.02 if nm == 'rod_top' else 0.06), ((SX0 + SX1) / 2, -0.03, z),
        WOOD_DARK, rot=(0, math.pi / 2, 0), verts=16)
cyl('nail', 0.006, 0.04, ((SX0 + SX1) / 2, -0.02, SZ1 + 0.12), INK, rot=(math.pi / 2, 0, 0), verts=8)
between('hang_l', ((SX0 + SX1) / 2, -0.025, SZ1 + 0.12), (SX0 + 0.04, -0.03, SZ1 + 0.015), 0.003, CORD)
between('hang_r', ((SX0 + SX1) / 2, -0.025, SZ1 + 0.12), (SX1 - 0.04, -0.03, SZ1 + 0.015), 0.003, CORD)

# ---------------------------------------------------------------- the desk and what is on it
DW, DD, DT = 1.56, 0.64, 0.055
box('desk_top', (DW, DD, DT), (0, DESK_Y, DESK_TOP - DT / 2), LACQUER, bevel=0.012)
box('desk_apron', (DW - 0.12, DD - 0.10, 0.07), (0, DESK_Y, DESK_TOP - DT - 0.035), LACQUER, bevel=0.006)
for sx in (-1, 1):
    for sy in (-1, 1):
        box(f'leg{sx}{sy}', (0.065, 0.065, DESK_TOP - DT), (sx * (DW / 2 - 0.09), DESK_Y + sy * (DD / 2 - 0.07), (DESK_TOP - DT) / 2),
            LACQUER, bevel=0.008)
    box(f'stretcher{sx}', (0.04, DD - 0.14, 0.04), (sx * (DW / 2 - 0.09), DESK_Y, 0.12), LACQUER, bevel=0.005)
SKIRT = ramp_mat('skirt', 'ShaderNodeTexNoise', (0.09, 0.13, 0.22), (0.12, 0.17, 0.28), rough=0.95,
                 setup=noise_setup(14.0, 2.0))
box('desk_skirt', (DW - 0.18, 0.012, DESK_TOP - DT - 0.10), (0, DESK_Y - DD / 2 + 0.07, (DESK_TOP - DT - 0.10) / 2 + 0.10), SKIRT, bevel=0.003)
box('skirt_hem', (DW - 0.16, 0.018, 0.05), (0, DESK_Y - DD / 2 + 0.068, 0.125), mat('hem', (0.55, 0.16, 0.10), rough=0.8), bevel=0.004)
top = DESK_TOP
# inkstone with ink and an ink stick
box('inkstone', (0.20, 0.13, 0.035), (-0.56, DESK_Y + 0.02, top + 0.0175), STONE, bevel=0.008)
box('ink_pool', (0.07, 0.05, 0.004), (-0.60, DESK_Y + 0.02, top + 0.034), INK, bevel=0.001)
box('ink_stick', (0.03, 0.10, 0.018), (-0.49, DESK_Y - 0.02, top + 0.044), INK, bevel=0.003, rot=(0, 0, 0.35))
# thread-bound books
for k, (dx, rz) in enumerate(((0.0, 0.05), (0.012, -0.06), (-0.006, 0.12))):
    zc = top + 0.012 + k * 0.024
    box(f'book{k}', (0.24, 0.17, 0.022), (-0.24 + dx, DESK_Y + 0.05, zc), BOOK, bevel=0.003, rot=(0, 0, rz))
    box(f'pages{k}', (0.232, 0.162, 0.016), (-0.24 + dx + 0.006, DESK_Y + 0.05, zc), PAGES, bevel=0.001, rot=(0, 0, rz))
# a sheet of paper and a brush in front of him
box('sheet', (0.30, 0.22, 0.002), (0.10, DESK_Y - 0.04, top + 0.001), PAGES, bevel=0, rot=(0, 0, -0.06))
between('brush', (0.30, DESK_Y - 0.10, top + 0.012), (0.48, DESK_Y + 0.02, top + 0.012), 0.006, BAMBOO)
# brush pot with brushes
cyl('pot', 0.06, 0.15, (0.50, DESK_Y + 0.12, top + 0.075), BAMBOO, verts=24, bevel=0.004)
for k, (dx, dy, h, lean) in enumerate(((-0.02, 0.0, 0.22, -0.12), (0.015, 0.01, 0.26, 0.08), (0.0, -0.02, 0.20, 0.18))):
    a = (0.50 + dx, DESK_Y + 0.12 + dy, top + 0.1)
    b = (0.50 + dx + lean * 0.4, DESK_Y + 0.12 + dy, top + 0.1 + h)
    between(f'pbrush{k}', a, b, 0.006, BAMBOO)
    sph(f'ptip{k}', 0.009, a, INK, scale=(1, 1, 1.6))
# an unlit oil lamp
cyl('lamp_foot', 0.045, 0.02, (0.66, DESK_Y - 0.05, top + 0.01), CLAY, verts=24)
cyl('lamp_stem', 0.012, 0.09, (0.66, DESK_Y - 0.05, top + 0.065), CLAY, verts=12)
cyl('lamp_bowl', 0.03, 0.03, (0.66, DESK_Y - 0.05, top + 0.12), CLAY, r2=0.05, verts=24)

# ---------------------------------------------------------------- Su Shi, seated behind the desk (the sample only;
# the film builds a posable figure in bl_film.py)
if __name__ == '__main__':
    # big-headed, so he reads at phone size; a pale robe with a dark cross collar; the tall square scholar's cap
    HX, HZ, HR = 0.0, 1.26, 0.165
    cyl('torso', 0.25, 0.56, (0, MAN_Y, 0.82), ROBE, r2=0.16, verts=40)
    box('stool', (0.42, 0.36, 0.46), (0, MAN_Y + 0.05, 0.23), WOOD_DARK, bevel=0.015)
    for sx in (-1, 1):
        between(f'thigh{sx}', (sx * 0.12, MAN_Y, 0.56), (sx * 0.13, MAN_Y - 0.40, 0.52), 0.085, ROBE)
        sph(f'knee{sx}', 0.088, (sx * 0.13, MAN_Y - 0.40, 0.52), ROBE)
        between(f'shin{sx}', (sx * 0.13, MAN_Y - 0.40, 0.52), (sx * 0.13, MAN_Y - 0.44, 0.06), 0.07, ROBE, r2=0.085)
        box(f'shoe{sx}', (0.09, 0.17, 0.06), (sx * 0.13, MAN_Y - 0.48, 0.03), HAT, bevel=0.02)
    cyl('neck', 0.05, 0.08, (0, MAN_Y, 1.10), SKIN, verts=16)
    head = sph('head', HR, (HX, MAN_Y, HZ), SKIN, scale=(1.0, 0.95, 0.97))
    sph('hair', HR * 1.02, (HX, MAN_Y + 0.025, HZ + 0.03), HAT, scale=(1.0, 0.95, 0.97))
    fy = MAN_Y - HR * 0.95


    def on_face(dx, dz, out=0.0):
        """A point on the head's front surface (out: how far in front of it)."""
        u = (HR ** 2 - dx ** 2 - dz ** 2 / 0.97 ** 2)
        return (HX + dx, MAN_Y - 0.95 * math.sqrt(max(u, 0)) - out, HZ + dz)


    for sx in (-1, 1):
        sph(f'eye{sx}', 0.021, on_face(sx * 0.058, 0.0, -0.005), INK, scale=(0.9, 0.5, 1.4))
        sph(f'glint{sx}', 0.006, on_face(sx * 0.051, 0.014, 0.004), mat(f'glint{sx}', (1, 1, 1), rough=0.2, emit=1.0))
        sph(f'cheek{sx}', 0.028, on_face(sx * 0.095, -0.045, -0.006), CHEEK, scale=(1, 0.35, 0.6))
        box(f'brow{sx}', (0.042, 0.012, 0.009), on_face(sx * 0.06, 0.056, 0.002), HAT, bevel=0.003, rot=(0, sx * 0.10, 0))
        sph(f'moust{sx}', 0.022, on_face(sx * 0.032, -0.082, 0.002), HAT, scale=(1.3, 0.45, 0.30), rot=(0, sx * -0.6, 0))
    bx, by, bz = on_face(0, -0.13, -0.01)
    sph('beard', 0.032, (bx, MAN_Y - 0.19, bz - 0.088), HAT, scale=(0.72, 0.45, 2.2))
    # the cap: a tall square inner crown and a lower outer wall around it
    cz = HZ + HR * 0.97
    frustum('cap_in', 0.22, 0.21, 0.27, 0.25, 0.30, (HX, MAN_Y + 0.015, cz - 0.06), HAT)       # widens upward
    box('cap_out', (0.29, 0.28, 0.15), (HX, MAN_Y + 0.012, cz - 0.0), HAT, bevel=0.016)          # the lower outer wall
    box('cap_fold', (0.010, 0.008, 0.13), (HX, MAN_Y - 0.13, cz + 0.0), mat('cap_fold', (0.12, 0.11, 0.13), rough=0.5), bevel=0.003)
    # cross collar: two dark bands meeting on the chest (right over left)
    box('collar_r', (0.05, 0.02, 0.22), (0.035, MAN_Y - 0.186, 0.985), TRIM, bevel=0.005, rot=(0.17, 0.50, 0))
    box('collar_l', (0.05, 0.02, 0.15), (-0.05, MAN_Y - 0.182, 1.01), TRIM, bevel=0.005, rot=(0.17, -0.50, 0))
    box('belt', (0.40, 0.40, 0.035), (0, MAN_Y, 0.80), mat('sash', (0.12, 0.14, 0.20), rough=0.7), bevel=0.01)
    # arms: wide sleeves from the shoulders to the desk, hands resting on it
    for sx in (-1, 1):
        sh = (sx * 0.17, MAN_Y - 0.02, 1.02)
        el = (sx * 0.24, MAN_Y - 0.22, top + 0.06)
        between(f'upper{sx}', sh, el, 0.055, ROBE)
        sph(f'elbow{sx}', 0.058, el, ROBE)
        hand = (sx * 0.16, DESK_Y + 0.16, top + 0.035)
        between(f'sleeve{sx}', el, hand, 0.06, ROBE, r2=0.075)
        sph(f'hand{sx}', 0.038, (hand[0] - sx * 0.01, hand[1] - 0.03, hand[2]), SKIN, scale=(1, 1.2, 0.8))

# ---------------------------------------------------------------- light
sd = bpy.data.lights.new('sun', 'SUN')
sd.angle = math.radians(1.2)
sd.energy = float(opt('--sun', '7.0'))
sd.color = (1.0, 0.74, 0.48)
sun = bpy.data.objects.new('sun', sd)
sc.collection.objects.link(sun)
SUN_DIR = Vector((0.40, 0.60, -0.70)).normalized()       # travelling right, into the back wall, down (as in route B)
sun.rotation_mode = 'QUATERNION'
sun.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(SUN_DIR)
fd = bpy.data.lights.new('fill', 'AREA')
fd.energy = float(opt('--fill', '30'))
fd.size = 3.0
fd.color = (1.0, 0.95, 0.90)
fill = bpy.data.objects.new('fill', fd)
sc.collection.objects.link(fill)
fill.location = (-0.8, -4.0, 1.6)
fill.rotation_mode = 'QUATERNION'
fill.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(Vector((0.2, 1.0, -0.15)))
wd = bpy.data.lights.new('window_glow', 'AREA')       # the paper window lights the wall and his left side a little
wd.energy = 25
wd.size = 0.8
wd.color = (1.0, 0.78, 0.5)
wl = bpy.data.objects.new('window_glow', wd)
sc.collection.objects.link(wl)
wl.location = ((WX0 + WX1) / 2, -0.06, (WZ0 + WZ1) / 2)
wl.rotation_euler = (math.radians(-90), 0, 0)

# dust in the air, so the sun shows as shafts
if float(opt('--haze', '0.012')) > 0:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -ROOM_D / 2 + 0.5, ROOM_H / 2))
    hz = bpy.context.active_object
    hz.name = 'haze'
    hz.scale = (ROOM_W, ROOM_D - 1, ROOM_H)
    hm = bpy.data.materials.new('haze')
    nt = tree(hm)
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    v = nt.nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Density'].default_value = float(opt('--haze', '0.012'))
    v.inputs['Anisotropy'].default_value = 0.45
    v.inputs['Color'].default_value = (1.0, 0.92, 0.82, 1)
    nt.links.new(v.outputs['Volume'], o.inputs['Volume'])
    hz.data.materials.append(hm)
    hz.visible_shadow = False

# ---------------------------------------------------------------- camera
cd = bpy.data.cameras.new('cam')
cd.sensor_fit = 'VERTICAL'
cd.sensor_height = 36
cd.lens = float(opt('--lens', '24'))
cd.clip_end = 40
cd.dof.use_dof = True
cd.dof.aperture_fstop = float(opt('--fstop', '2.8'))
cam = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(cam)
sc.camera = cam

if __name__ == '__main__':
    C0, A0, L0 = Vector((0, -3.40, 1.25)), Vector((0, MAN_Y, 1.05)), 40.0          # him at the desk; the strings just out of frame
    C1, A1, L1 = Vector((0, -3.50, 1.45)), Vector((0, BEAM_Y, 1.95)), 26.0          # up and wider: the whole beam over him


    def place(i):
        e = pose['frames'][i]['e']
        c = C0.lerp(C1, e)
        a = A0.lerp(A1, e)
        cam.location = c
        d = (a - c).normalized()
        cam.rotation_mode = 'QUATERNION'
        cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
        cd.dof.focus_distance = (a - c).length
        cd.lens = L0 + (L1 - L0) * e
        t = i / FPS
        for k, piv in enumerate(strings):        # a slight sway, each string its own phase
            piv.rotation_euler = (0.035 * math.sin(2 * math.pi * (0.45 * t + k * 0.137)), 0.02 * math.sin(2 * math.pi * (0.31 * t + k * 0.29)), 0)


    os.makedirs(OUTD, exist_ok=True)
    frames = range(len(pose['frames']))
    if opt('--frames'):
        frames = [int(x) - 1 for x in opt('--frames').split(',')]
    t0 = time.time()
    for i in frames:
        place(i)
        sc.render.filepath = os.path.join(OUTD, f'f{i + 1:04d}.png')
        bpy.ops.render.render(write_still=True)
    print(f'render {len(list(frames))} frames in {time.time() - t0:.1f} s', flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTD, 'd3.blend'))
    print('done d3', flush=True)
