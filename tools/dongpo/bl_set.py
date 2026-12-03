"""Blender side of the route samples: build Su Shi's room from out/dongpo/layers (tools/dongpo/art.py) and render the
frames listed in out/dongpo/pose.json. Run by route_blender.py, not by hand:

    blender -b --factory-startup --python-exit-code 1 -P tools/dongpo/bl_set.py -- --mode hd2d|ortho --out DIR [--lights 0]

Both modes stand the same art layers at the same depths (metres in front of the wall) and use the same sun direction.
  ortho  route C: orthographic camera, 135 x 240 render, one render pixel per art cell; the view moves in whole cells.
         Materials are the art's colour emitted at 0.58 (linear; about 0.78 of it in sRGB, the palette's shaded step) plus
         diffuse light, with a sun sized so a fully lit surface comes back to the drawn colour; so lit areas show the art
         as drawn and only shadows differ. --lights 0: emission 1.0 and no sun, which must reproduce the flat route.
  hd2d   route B: perspective camera at 1080 x 1920 that tilts up from the desk to the beam, warm low sun, cool ambient,
         a front fill, depth of field; a floor, a ceiling, side walls and the beam's underside are added as 3D planes.
         Writes metrics.json: the on-screen size (page px) of one art cell on each layer, per frame.
No keyframes: the camera is set per frame from pose.json and each frame rendered as a still (avoids the 5.x action API).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index('--') + 1:]
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731
MODE = opt('--mode')
LIGHTS = opt('--lights', '1') == '1'
OUTD = opt('--out')
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
LD = os.path.join(REPO, 'out', 'dongpo', 'layers')
meta = json.load(open(os.path.join(LD, 'layers.json')))
pose = json.load(open(os.path.join(REPO, 'out', 'dongpo', 'pose.json')))
AW, AH, FLOOR, ROOF = meta['aw'], meta['ah'], meta['floor'], meta['roof']
BEAM0, BEAM1 = meta['beam']
VIEW = pose['view']
U = 0.02
DEPTH = {'wall': 0.0, 'floor': 0.10, 'beam': 0.30, 'man': 0.70, 'desk': 0.80}   # back to front, as art.layers() stacks them
SUN_DIR = Vector((0.40, 0.60, -0.70)).normalized()       # direction the light travels: right, into the wall, down
E_SHADE = 0.58                                           # linear emission of the shaded step (0.78 in sRGB)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_percentage = 100
if MODE == 'ortho':
    sc.render.resolution_x, sc.render.resolution_y = AW, VIEW
    sc.render.filter_size = 0.0
    sc.eevee.taa_render_samples = 16
else:
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.eevee.taa_render_samples = 48
for attr, val in (('use_shadows', True), ('use_raytracing', MODE != 'ortho')):   # no bounce light in C: lit = drawn
    if hasattr(sc.eevee, attr):
        setattr(sc.eevee, attr, val)

world = bpy.data.worlds.new('world')
sc.world = world
if world.node_tree is None:
    world.use_nodes = True
bg = world.node_tree.nodes['Background']
if MODE == 'ortho':
    bg.inputs['Strength'].default_value = 0.0
else:
    bg.inputs['Color'].default_value = (0.55, 0.62, 0.80, 1)      # cool dawn sky light
    bg.inputs['Strength'].default_value = float(opt('--amb', '0.35'))


def nodes_of(m):
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return nt


def load(name):
    im = bpy.data.images.load(os.path.join(LD, name))
    im.alpha_mode = 'STRAIGHT'
    return im


def solid(name, rgb):
    im = bpy.data.images.new(name, 1, 1)
    im.pixels[:] = (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1.0)
    im.pack()
    return im


def material(name, im, repeat=None, emit_hd=0.15):
    m = bpy.data.materials.new(name)
    if hasattr(m, 'surface_render_method'):
        m.surface_render_method = 'DITHERED'
    if hasattr(m, 'use_transparent_shadow'):
        m.use_transparent_shadow = True
    nt = nodes_of(m)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = im
    tex.interpolation = 'Closest'
    if repeat:
        mp = nt.nodes.new('ShaderNodeMapping')
        co = nt.nodes.new('ShaderNodeTexCoord')
        mp.inputs['Scale'].default_value = (repeat[0], repeat[1], 1)
        nt.links.new(co.outputs['UV'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
    if MODE == 'ortho':
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Strength'].default_value = E_SHADE if LIGHTS else 1.0
        nt.links.new(tex.outputs['Color'], em.inputs['Color'])
        surf = em.outputs['Emission']
        if LIGHTS:
            df = nt.nodes.new('ShaderNodeBsdfDiffuse')
            df.inputs['Roughness'].default_value = 0.0
            nt.links.new(tex.outputs['Color'], df.inputs['Color'])
            add = nt.nodes.new('ShaderNodeAddShader')
            nt.links.new(em.outputs['Emission'], add.inputs[0])
            nt.links.new(df.outputs['BSDF'], add.inputs[1])
            surf = add.outputs['Shader']
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(tex.outputs['Alpha'], mix.inputs['Fac'])
        nt.links.new(tr.outputs['BSDF'], mix.inputs[1])
        nt.links.new(surf, mix.inputs[2])
        nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    else:
        b = nt.nodes.new('ShaderNodeBsdfPrincipled')
        b.inputs['Roughness'].default_value = 0.9
        for k in ('Specular IOR Level', 'Specular'):
            if k in b.inputs:
                b.inputs[k].default_value = 0.05
        nt.links.new(tex.outputs['Color'], b.inputs['Base Color'])
        nt.links.new(tex.outputs['Alpha'], b.inputs['Alpha'])
        nt.links.new(tex.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = emit_hd
        nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    return m


def plane(name, w, h, loc, rot, mat):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (w, h, 1)
    ob.data.materials.append(mat)
    return ob


def stand(name, emit_hd=0.15):
    """A full-canvas layer (AW x AH cells) upright at y = -DEPTH[name], art row r's top edge at z = (FLOOR - r) * U."""
    return plane(name, AW * U, AH * U, (0, -DEPTH[name], (FLOOR - AH / 2) * U), (math.pi / 2, 0, 0),
                 material(name, load(f'{name}.png'), emit_hd=emit_hd))


# ---------------------------------------------------------------- the set
stand('wall', emit_hd=0.12)
stand('beam')
stand('man', emit_hd=0.25)
stand('desk')
if MODE == 'ortho':
    stand('floor')
else:
    # floor: the plank pattern (two plank rows, 38 cells wide) repeated on a horizontal plane
    from_floor = bpy.data.images.load(os.path.join(LD, 'floor.png'))
    tile = bpy.data.images.new('floor_tile', 38, 14, alpha=True)
    fw, fh = from_floor.size
    src = list(from_floor.pixels)
    px = []
    for r in range(14):                       # tile row r (bottom-up) = art row FLOOR + 13 - r
        ar = FLOOR + 13 - r
        br = fh - 1 - ar                      # Blender rows are bottom-up
        for c in range(38):
            i = (br * fw + c) * 4
            px += src[i:i + 4]
    tile.pixels[:] = px
    tile.pack()
    L, D = 6.0, 7.0
    plane('floor3d', L, D, (0, -D / 2, 0), (0, 0, 0), material('floor3d', tile, repeat=(L / (38 * U), D / (14 * U)), emit_hd=0.15))
    # ceiling under the roof: dark boards with rafters running away from the wall, facing down
    ceil = bpy.data.images.new('ceil_tile', 9, 4, alpha=True)
    T, t, K = (122, 86, 60), (86, 60, 42), (29, 26, 36)
    rowc = [T, T, T, T, K, t, t, t, t]
    ceil.pixels[:] = [v for _ in range(4) for col in rowc for v in (col[0] / 255, col[1] / 255, col[2] / 255, 1.0)]
    ceil.pack()
    zc = (FLOOR - ROOF) * U
    ceiling = plane('ceiling', L, D, (0, -D / 2, zc), (math.pi, 0, 0), material('ceiling', ceil, repeat=(L / (9 * U), D / (4 * U)), emit_hd=0.15))
    ceiling.visible_shadow = False             # the room is open to the sun at the front and above
    cream = material('side', solid('cream', (238, 229, 208)), emit_hd=0.25)
    for sx in (-1, 1):
        plane(f'side{sx}', D, zc, (sx * AW * U / 2, -D / 2, zc / 2), (math.pi / 2, 0, math.pi / 2), cream).visible_shadow = False
    # the beam's underside, between its face (the beam layer) and the wall
    zb = (FLOOR - (BEAM1 + 2)) * U
    plane('beam_under', AW * U, DEPTH['beam'] - 0.02, (0, -DEPTH['beam'] / 2 - 0.01, zb), (math.pi, 0, 0),
          material('beam_under', solid('beam_dark', (86, 60, 42)), emit_hd=0.2))

# ---------------------------------------------------------------- light
if LIGHTS:
    sd = bpy.data.lights.new('sun', 'SUN')
    sd.angle = math.radians(0.5) if MODE != 'ortho' else 0.0
    if MODE == 'ortho':                                   # hard shadow edges: no filtering, no jitter
        for attr, val in (('shadow_filter_radius', 0.0), ('use_shadow_jitter', False)):
            if hasattr(sd, attr):
                setattr(sd, attr, val)
    sun = bpy.data.objects.new('sun', sd)
    sc.collection.objects.link(sun)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(SUN_DIR)
    if MODE == 'ortho':
        cos_wall = SUN_DIR.dot(Vector((0, 1, 0)))     # the upright layers face -y
        sd.energy = math.pi * (1.0 - E_SHADE) / cos_wall   # Eevee: diffuse radiance = albedo * energy * cos / pi
        sd.color = (1, 1, 1)
    else:
        sd.energy = float(opt('--sun', '3.7'))
        sd.color = (1.0, 0.78, 0.55)
        fd = bpy.data.lights.new('fill', 'AREA')
        fd.energy = 40
        fd.size = 2.5
        fd.color = (0.92, 0.95, 1.0)
        fill = bpy.data.objects.new('fill', fd)
        sc.collection.objects.link(fill)
        fill.location = (0.0, -3.6, 1.0)
        fill.rotation_euler = (math.radians(80), 0, 0)

# ---------------------------------------------------------------- camera
cd = bpy.data.cameras.new('cam')
cd.sensor_fit = 'VERTICAL'
cd.sensor_height = 36
cd.clip_end = 60
cam = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(cam)
sc.camera = cam
CAM_Y, CAM_Z = -3.4, 1.35
if MODE == 'ortho':
    cd.type = 'ORTHO'
    cd.ortho_scale = VIEW * U
else:
    cd.lens = 26
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 1.8


def place(i):
    p = pose['frames'][i]
    if MODE == 'ortho':
        top = round(p['top'])
        cam.location = (0, -6.0, (FLOOR - (top + VIEW / 2)) * U)
        cam.rotation_euler = (math.pi / 2, 0, 0)
    else:
        e = p['e']
        cy, cz = CAM_Y + 0.6 * e, CAM_Z + 1.05 * e       # the camera rises and leans in as it tilts up
        aim_z = 1.80 + (4.50 - 1.80) * e                # where the camera looks on the wall
        pitch = math.atan2(aim_z - cz, -cy)
        cam.location = (0, cy, cz)
        cam.rotation_euler = (math.pi / 2 + pitch, 0, 0)
        near = -CAM_Y - DEPTH['man'] + 0.05              # on him at the start, on the beam at the end
        far = math.hypot(-(CAM_Y + 0.6) - DEPTH['beam'], (FLOOR - BEAM1) * U - (CAM_Z + 1.05))
        cd.dof.focus_distance = near + (far - near) * e


SAMPLE = {   # layer: (depth, rows, cols) of its drawn part, for the on-screen cell size
    'wall': (DEPTH['wall'], (ROOF, FLOOR - 1), (6, AW - 7)),
    'beam': (DEPTH['beam'], (BEAM0, meta['str'][1]), (0, AW - 1)),
    'man': (DEPTH['man'], (meta['man'][1], meta['man'][1] + meta['man'][3] - 1), (meta['man'][0], meta['man'][0] + meta['man'][2] - 1)),
    'desk': (DEPTH['desk'], (230, FLOOR - 1), (20, 116)),
}


def cell_sizes():
    """Page px of one art cell (vertical and horizontal edge) at points spread over each layer's drawn part, for the
    points inside the frame; plus the floor's and the ceiling's cells along x."""
    res = {}
    rx, ry = sc.render.resolution_x, sc.render.resolution_y
    bpy.context.view_layer.update()

    def px(p):
        v = world_to_camera_view(sc, cam, p)
        return Vector((v.x * rx, v.y * ry)), v

    for name, (d, (r0, r1), (c0, c1)) in SAMPLE.items():
        sizes = []
        for a in range(5):
            for b in range(9):
                c = c0 + (c1 - c0) * a / 4
                r = r0 + (r1 - r0) * b / 8
                p = Vector(((c - AW / 2) * U, -d, (FLOOR - r) * U))
                q0, v = px(p)
                if not (0 <= v.x <= 1 and 0 <= v.y <= 1 and v.z > 0):
                    continue
                sizes.append((px(p + Vector((0, 0, U)))[0] - q0).length)
                sizes.append((px(p + Vector((U, 0, 0)))[0] - q0).length)
        if sizes:
            res[name] = [min(sizes), max(sizes)]
    if MODE == 'hd2d':
        for name, z in (('floor', 0.0), ('ceiling', (FLOOR - ROOF) * U)):
            sizes = []
            for y in [-0.2 - 0.4 * k for k in range(9)]:
                for x in (-1.0, 0.0, 1.0):
                    p = Vector((x, y, z))
                    q0, v = px(p)
                    if 0 <= v.x <= 1 and 0 <= v.y <= 1 and v.z > 0:
                        sizes.append((px(p + Vector((U, 0, 0)))[0] - q0).length)
            if sizes:
                res[name] = [min(sizes), max(sizes)]
    return res


os.makedirs(OUTD, exist_ok=True)
frames = range(len(pose['frames']))
if opt('--frames'):
    frames = [int(x) - 1 for x in opt('--frames').split(',')]
metrics = {}
for i in frames:
    place(i)
    sc.render.filepath = os.path.join(OUTD, f'f{i + 1:04d}.png')
    bpy.ops.render.render(write_still=True)
    if MODE == 'hd2d':
        metrics[i + 1] = cell_sizes()
if MODE == 'hd2d':
    json.dump(metrics, open(os.path.join(OUTD, 'metrics.json'), 'w'), indent=0)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTD, f'{MODE}.blend'))
print('done', MODE, len(list(frames)), flush=True)
