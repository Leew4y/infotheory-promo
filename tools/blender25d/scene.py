"""2.5D test of the changeblind office in Blender: the flat pixel layers (tools/blender25d/layers.py) stood up at
different depths, lit by a sun through the window (with haze, so the beam shows), filmed by a camera that pushes in.

    blender -b --factory-startup -P tools/blender25d/scene.py -- [--frames 1,120,240] [--all] [--res 0.5]

--frames renders single stills (PNG) to out/blender25d/stills/; --all renders every frame to out/blender25d/frames/;
--res scales the 1080 x 1920 resolution (0.5 for a quick look). The scene is also saved as out/blender25d/office.blend.
Pixel textures use 'Closest' interpolation, so the art keeps hard pixel edges however close the camera comes.
Colour management is 'Standard', so the palette is not tone-mapped away from office.py's colours.
Deterministic: no random numbers; Eevee's sampling is fixed per frame.
"""
import json
import math
import os
import sys

import bpy

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(REPO, 'out', 'blender25d')
LAYERS = os.path.join(OUT, 'layers')
U = 0.02                     # metres per art cell
FPS, SECONDS = 30, 8
N = FPS * SECONDS

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731

meta = json.load(open(os.path.join(LAYERS, 'layers.json')))
FLOOR_ROW, ART_W = meta['floor_row'], meta['art_w']
L = meta['layers']

# ---------------------------------------------------------------- empty scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, N
for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = engine
        break
    except TypeError:
        continue
sc.eevee.taa_render_samples = 48
for attr, val in (('use_volumetric_shadows', True), ('volumetric_tile_size', '4'), ('volumetric_samples', 64),
                  ('use_shadows', True), ('use_raytracing', True)):
    if hasattr(sc.eevee, attr):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
scale = float(opt('--res', '1'))
sc.render.resolution_x, sc.render.resolution_y = round(1080 * scale), round(1920 * scale)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'


def image(name):
    im = bpy.data.images.load(os.path.join(LAYERS, f'{name}.png'))
    im.alpha_mode = 'STRAIGHT'
    return im


def sprite_material(name, im, emit=0.35, repeat=None):
    """Lit by the scene, with some of its own colour emitted so shaded parts keep the palette readable."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    if hasattr(m, 'surface_render_method'):
        m.surface_render_method = 'DITHERED'
    if hasattr(m, 'use_transparent_shadow'):
        m.use_transparent_shadow = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = im
    tex.interpolation = 'Closest'
    if repeat:
        mapping = nt.nodes.new('ShaderNodeMapping')
        coord = nt.nodes.new('ShaderNodeTexCoord')
        mapping.inputs['Scale'].default_value = (repeat[0], repeat[1], 1)
        nt.links.new(coord.outputs['UV'], mapping.inputs['Vector'])
        nt.links.new(mapping.outputs['Vector'], tex.inputs['Vector'])
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.9
    for k in ('Specular IOR Level', 'Specular'):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = 0.1
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    emitk = 'Emission Color' if 'Emission Color' in bsdf.inputs else 'Emission'
    nt.links.new(tex.outputs['Color'], bsdf.inputs[emitk])
    bsdf.inputs['Emission Strength'].default_value = emit
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def plane(name, w, h, loc, rot=(math.pi / 2, 0, 0), mat=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (w, h, 1)
    if mat:
        ob.data.materials.append(mat)
    return ob


def stand(name, depth, x_shift=0.0, emit=0.35):
    """A layer as an upright plane at y = -depth, placed where office.py draws it (x_shift moves it sideways, m)."""
    g = L[name]
    w, h = g['w'] * U, g['h'] * U
    x = (g['x0'] + g['w'] / 2 - ART_W / 2) * U + x_shift
    z = (FLOOR_ROW - (g['y0'] + g['h'])) * U + h / 2
    return plane(name, w, h, (x, -depth, z), mat=sprite_material(name, image(name), emit))


def voxel_material():
    m = bpy.data.materials.get('voxel')
    if m:
        return m
    m = bpy.data.materials.new('voxel')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'Col'
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.85
    for k in ('Specular IOR Level', 'Specular'):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = 0.15
    nt.links.new(attr.outputs['Color'], bsdf.inputs['Base Color'])
    emitk = 'Emission Color' if 'Emission Color' in bsdf.inputs else 'Emission'
    nt.links.new(attr.outputs['Color'], bsdf.inputs[emitk])
    bsdf.inputs['Emission Strength'].default_value = float(opt('--voxel-emit', '0.22'))
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def voxel(name, yc, depth_px, x_shift=0.0, rows=None, zlift=0.0):
    """A layer as voxels: every opaque art pixel a box U x U wide and depth_px * U deep, centred at y = yc.
    rows=(r0, r1) keeps only those rows of the layer (half-open, from its top). The colour is the pixel's own."""
    import bmesh
    g = L[name]
    im = image(name)
    w, h = im.size
    px = list(im.pixels)
    x_left = (g['x0'] - ART_W / 2) * U + x_shift
    z_bottom = (FLOOR_ROW - (g['y0'] + g['h'])) * U + zlift
    d = depth_px * U
    bm = bmesh.new()
    col = bm.loops.layers.color.new('Col')
    r0, r1 = rows if rows else (0, h)
    for r in range(r0, r1):              # r: row from the top of the layer
        for c in range(w):
            i = ((h - 1 - r) * w + c) * 4   # Blender stores images bottom-up
            if px[i + 3] < 0.5:
                continue
            rgba = (px[i], px[i + 1], px[i + 2], 1.0)
            x0, z0 = x_left + c * U, z_bottom + (h - 1 - r) * U
            v = [bm.verts.new((x0 + dx * U, yc + (dy - 0.5) * d, z0 + dz * U))
                 for dx in (0, 1) for dy in (0, 1) for dz in (0, 1)]
            for a, b_, c_, d_ in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                f = bm.faces.new((v[a], v[b_], v[c_], v[d_]))
                for lp in f.loops:
                    lp[col] = rgba
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + '_vox')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name + '_vox', me)
    sc.collection.objects.link(ob)
    me.materials.append(voxel_material())
    return ob


VOXEL = '--voxel' in argv

# ---------------------------------------------------------------- the set
wall = stand('wall', 0.0, emit=0.25)
wall_top_z = (FLOOR_ROW - L['wall']['y0']) * U
# plain wall above the art (the page's text sits here in portrait), same cream as the wall
cream_im = bpy.data.images.new('cream', 1, 1)
cream_im.pixels[:] = (238 / 255, 229 / 255, 208 / 255, 1.0)      # PAL 'C', the same sRGB value as the art's wall
cream_im.pack()                                                    # a generated image is not kept in the .blend otherwise
cream = sprite_material('cream', cream_im, emit=0.25)
upper = plane('wall_upper', ART_W * U, 4.0, (0, 0, wall_top_z + 2.0), mat=cream)
side_l = plane('wall_side_l', 3.0, 7.0, (-ART_W * U / 2 - 1.5, 0, 3.5), mat=cream)
side_r = plane('wall_side_r', 3.0, 7.0, (ART_W * U / 2 + 1.5, 0, 3.5), mat=cream)

if VOXEL:
    # depths in art pixels; the desk is a deep block, what stands on it is thin and sits mid-desk
    desk_top = 138 - L['desk']['y0']                    # row of the desk top in the desk layer
    shelf = voxel('shelf', -0.07, 7)
    acc = voxel('acc', -0.30, 6)
    desk = voxel('desk', -0.70, 25, rows=(desk_top, L['desk']['h']))
    voxel('desk', -0.70, 5, rows=(0, desk_top))
    plant = voxel('plant', -1.55, 11, x_shift=0.42)
else:
    shelf = stand('shelf', 0.10)
    acc = stand('acc', 0.55, emit=0.4)
    desk = stand('desk', 0.80)
    plant = stand('plant', 1.55, x_shift=0.42)

# floor: the plank tile repeated, wood running across
ft = L['floor_tile']
fw, fd = 8.0, 6.0
floor = plane('floor', fw, fd, (0, -fd / 2 + 0.001, 0), rot=(0, 0, 0),
              mat=sprite_material('floor', image('floor_tile'), emit=0.15,
                                  repeat=(fw / (ft['w'] * U), fd / (ft['h'] * U))))

# sky behind the window: emits its own light
sky_im = image('sky')
skym = bpy.data.materials.new('sky')
skym.use_nodes = True
nt = skym.node_tree
nt.nodes.clear()
o = nt.nodes.new('ShaderNodeOutputMaterial')
t = nt.nodes.new('ShaderNodeTexImage')
t.image = sky_im
t.interpolation = 'Closest'
e = nt.nodes.new('ShaderNodeEmission')
e.inputs['Strength'].default_value = 1.4
nt.links.new(t.outputs['Color'], e.inputs['Color'])
nt.links.new(e.outputs['Emission'], o.inputs['Surface'])
win_x = (29 - ART_W / 2) * U
win_z = (FLOOR_ROW - 89) * U
sky = plane('sky', 2.4, 1.8, (win_x - 0.3, 0.9, win_z + 0.2), mat=skym)
sky.visible_shadow = False if hasattr(sky, 'visible_shadow') else None

# ---------------------------------------------------------------- light
world = bpy.data.worlds.new('world')
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.82, 0.78, 0.72, 1)
bg.inputs['Strength'].default_value = 0.35
# haze inside the room only, so the sun's beam through the window shows (a world volume also dims the sun outside)
HAZE = float(opt('--haze', '0'))   # 0: none (a room volume veils the whole picture at any density that shows a beam)
if HAZE > 0:
  bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.6, 1.4))
  haze = bpy.context.active_object
  haze.name = 'haze'
  haze.scale = (ART_W * U - 0.02, 3.18, 2.78)
  hz = bpy.data.materials.new('haze')
  hz.use_nodes = True
  hz.node_tree.nodes.clear()
  ho = hz.node_tree.nodes.new('ShaderNodeOutputMaterial')
  hv = hz.node_tree.nodes.new('ShaderNodeVolumeScatter')
  hv.inputs['Density'].default_value = HAZE
  hv.inputs['Anisotropy'].default_value = 0.35
  hz.node_tree.links.new(hv.outputs['Volume'], ho.inputs['Volume'])
  haze.data.materials.append(hz)
  haze.visible_shadow = False

sun_data = bpy.data.lights.new('sun', 'SUN')
sun_data.energy = 9.0
sun_data.color = (1.0, 0.90, 0.74)
sun_data.angle = math.radians(0.8)
sun = bpy.data.objects.new('sun', sun_data)
sc.collection.objects.link(sun)
d = (0.50, -0.62, -0.80)          # from the window (left, behind the wall, high) down onto the desk and floor
sun.rotation_mode = 'QUATERNION'
from mathutils import Vector  # noqa: E402
sun.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(Vector(d).normalized())

fill_data = bpy.data.lights.new('fill', 'AREA')
fill_data.energy = 60
fill_data.size = 3.0
fill_data.color = (1.0, 0.95, 0.88)
fill = bpy.data.objects.new('fill', fill_data)
sc.collection.objects.link(fill)
fill.location = (0.6, -3.5, 2.6)
fill.rotation_euler = (math.radians(62), 0, math.radians(10))
if hasattr(fill_data, 'volume_factor'):
    fill_data.volume_factor = 0.0

# --hd2d: a warm lamp in front of the set, so the flat sprites cast their shadows on the wall and the floor (the step the
# HD-2D developers name as what made flat pixel sprites sit in a 3D set)
if '--hd2d' in argv:
    lamp_data = bpy.data.lights.new('lamp', 'POINT')
    lamp_data.energy = float(opt('--lamp', '60'))
    lamp_data.color = (1.0, 0.86, 0.66)
    lamp_data.shadow_soft_size = 0.04
    lamp = bpy.data.objects.new('lamp', lamp_data)
    sc.collection.objects.link(lamp)
    lamp.location = (0.85, -1.35, 1.75)
    fill_data.energy = 25

# ---------------------------------------------------------------- camera: a slow push-in with a little drift
cam_data = bpy.data.cameras.new('cam')
cam_data.sensor_fit = 'VERTICAL'
cam_data.sensor_height = 36
cam_data.lens = 38
cam_data.dof.use_dof = True
cam_data.dof.focus_object = acc
cam_data.dof.aperture_fstop = 2.2
cam = bpy.data.objects.new('cam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
cam.rotation_euler = (math.radians(88), 0, 0)


def ease(k):
    return k * k * (3 - 2 * k)


for f, (x, y, z) in ((1, (-0.10, -4.4, 1.55)), (N, (0.12, -3.0, 1.28))):
    cam.location = (x, y, z)
    cam.keyframe_insert('location', frame=f)
for fc in cam.animation_data.action.fcurves if cam.animation_data.action and hasattr(cam.animation_data.action, 'fcurves') else []:
    for kp in fc.keyframe_points:
        kp.interpolation = 'BEZIER'
        kp.easing = 'AUTO'

os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'office.blend'))

if '--frames' in argv:
    sd = os.path.join(OUT, 'stills')
    os.makedirs(sd, exist_ok=True)
    for f in [int(x) for x in opt('--frames').split(',')]:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(sd, f'f{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print('wrote', sc.render.filepath, flush=True)
if '--all' in argv:
    fd_ = os.path.join(OUT, 'frames')
    os.makedirs(fd_, exist_ok=True)
    sc.render.filepath = os.path.join(fd_, '')
    bpy.ops.render.render(animation=True)
