"""Build the five animation loops with Blender 4.3 in background mode.

blender -b --python-exit-code 1 -P frontend/scripts/model-yappo.py -- /tmp/Yappo.blend
"""

import sys
from math import cos, pi, sin
from pathlib import Path

import bpy as b
from mathutils import Vector

if not b.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode with an output path after --")
output, = sys.argv[sys.argv.index("--") + 1:]
destination = Path(output).resolve()
if destination.suffix != ".blend" or destination.exists():
    raise ValueError("Choose a new .blend file")

b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = 28
s.cycles.use_denoising = False
s.render.resolution_x = s.render.resolution_y = 432
s.render.resolution_percentage = 100
s.render.film_transparent = True
s.render.image_settings.file_format = 'PNG'
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
s.world = b.data.worlds.new('Sky')
s.world.color = (0.26, 0.32, 0.47)
mats = {}

def mat(h):
    if h in mats:
        return mats[h]
    m = b.data.materials.new(h)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = tuple(((int(h[i:i + 2], 16) / 255) ** 2.2 for i in [0, 2, 4])) + (1,)
    p.inputs['Roughness'].default_value = 0.21 if h in ('141431', 'fffef3') else 0.45
    if h == 'fffef3':
        p.inputs['Emission Color'].default_value = (1, 1, 0.95, 1)
        p.inputs['Emission Strength'].default_value = 0.6
    mats[h] = m
    return m

def root(name, pos, parent=None):
    ob = b.data.objects.new(name, None)
    s.collection.objects.link(ob)
    ob.parent = parent
    ob.location = pos
    return ob

def ball(name, loc, scale, h, parent=None, ry=0, taper=0):
    b.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32)
    obj = b.context.object
    obj.name = name
    obj.parent = parent
    obj.location = loc
    obj.scale = scale
    obj.rotation_euler.y = ry
    if taper:
        for v in obj.data.vertices:
            v.co.x *= 1 + v.co.z * taper
            v.co.y *= 1 + v.co.z * taper
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.materials.append(mat(h))
    return obj

def arc(name, pts, radius, h, parent):
    cu = b.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 5
    cu.resolution_u = 16
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for p, loc in zip(sp.bezier_points, pts):
        p.co = loc
        p.handle_left_type = p.handle_right_type = 'AUTO'
    obj = b.data.objects.new(name, cu)
    s.collection.objects.link(obj)
    obj.parent = parent
    cu.materials.append(mat(h))
    for loc in (pts[0], pts[-1]):
        ball(name, loc, (radius,) * 3, h, parent)
    return obj

green = '77dc29'
lime = 'cefb65'
leaf = '40bc3a'
mint = '12a875'
ink = '171839'
blue = '2460e7'
red = 'ff493e'
gold = 'ffb018'
body = root('Yappo', (0, 0, 0))
chest = root('Breath', (0, 0, 0), body)
head = root('Nod', (0, 0, 2.52), chest)
ball('Body', (0, 0, 1.19), (0.95, 0.75, 1.01), green, chest, taper=-0.13)
ball('Bib', (0, -0.46, 1.14), (0.723, 0.36, 0.78), lime, chest)
for i in [-1, 1]:
    ball('Leg', (0.418 * i, 0, 0.365), (0.172, 0.16, 0.3), 'ff8511', body)
    ball('Foot', (0.425 * i, -0.12, 0.19), (0.33, 0.38, 0.163), 'ff9e17', body)
    for j in [-1, 0, 1]:
        t = ball('Toe', (0.425 * i + 0.179 * j, -0.35, 0.174), (0.136, 0.323 - abs(j) * 0.04, 0.131), 'ffac1d', body)
        t.rotation_euler.z = 0.22 * j
for x, z in [(-0.205, 1.115), (0.205, 1.115), (0, 0.91)]:
    for side in (-1, 1):
        ball('Bib feathers', (x + side * 0.053, -0.8 + abs(x) * 0.089, z), (0.086, 0.042, 0.118), 'a8e83e', chest, side * 0.73, 0.1)
ball('Head', (0, 0, 0), (1.205, 0.948, 1.042), green, head, taper=-0.075)
arc('Headband', [(1.267 * cos(a * pi / 8), 0.048, 1.094 * sin(a * pi / 8) - 0.01) for a in range(9)], 0.115, blue, head)
for i, angle, z, length, col in [(-1, -0.54, 1.075, 0.325, 'ff8720'), (1, 0.66, 1.087, 0.34, red), (0, 0.25, 1.167, 0.425, 'ff563b')]:
    ball('Crest', (i * 0.214, -0.255 if not i else -0.186, z), (0.145, 0.118, length), col, head, angle, 0.29)
eyes = []
wings = []
for i in [-1, 1]:
    ball('Cushion', (i * 1.155, -0.008, -0.09), (0.218, 0.445, 0.49), ink, head)
    ball('Earphone', (i * 1.292, 0.002, -0.09), (0.243, 0.405, 0.447), red, head)
    ball('Ear plate', (i * 1.455, -0.019, -0.09), (0.099, 0.297, 0.318), 'fc7251', head)
    ball('Yappo dot', (i * 1.534, -0.037, -0.09), (0.039, 0.109, 0.115), gold, head)
    ball('Face', (i * 0.396, -0.703, -0.088), (0.597, 0.295, 0.644), 'c4f94d', head, i * 0.19)
    ball('Cheek', (i * 0.803, -0.907, -0.33), (0.148, 0.057, 0.086), 'ff8386', head, i * -0.15)
    eye = root('Blink', (i * 0.419, -0.93, 0.008), head)
    eyes.append(eye)
    ball('Eye white', (0, 0, 0), (0.349, 0.212, 0.412), 'fff9d9', eye)
    ball('Iris', (-i * 0.043, -0.155, 0.016), (0.258, 0.132, 0.307), '353161', eye)
    ball('Pupil', (-i * 0.043, -0.188, 0.039), (0.231, 0.129, 0.266), '141431', eye)
    ball('Catchlight', (-i * 0.043 - 0.079, -0.311, 0.142), (0.072, 0.037, 0.078), 'fffef3', eye)
    ball('Catchlight', (-i * 0.043 + 0.068, -0.314, -0.055), (0.036, 0.024, 0.036), 'fffef3', eye)
    arc('Brow', [(i * 0.278, -0.862, 0.49), (i * 0.397, -0.835, 0.551), (i * 0.532, -0.77, 0.545)], 0.047, '247641', head)
    wing = root('Wing', (0.792 * i, 0.042, 1.377), chest)
    wings.append(wing)
    ball('Coverts', (0, 0, -0.333), (0.339, 0.405, 0.57), leaf, wing, taper=0.14)
    for k in range(3):
        ball('Feather', (i * (-0.185 + 0.181 * k), -0.189, -0.567 + k * 0.072), (0.161, 0.197, 0.505 - k * 0.033), [mint, '18b969', '36c54d'][k], wing, (1 - k) * i * 0.12, 0.16)
    ball('Feather', (0, -0.302, -0.259), (0.256, 0.117, 0.314), '63d629', wing, taper=0.18)

jaw = root('Jaw', (0, -1.03, -0.335), head)
gape = ball('Smile', (0, -1.115, -0.34), (0.247, 0.185, 0.16), '641a2b', head)
ball('Lower beak', (0, -0.131, -0.09), (0.238, 0.222, 0.174), 'ff8312', jaw, taper=0.35)
ball('Tongue', (0, -0.215, -0.004), (0.146, 0.145, 0.05), 'ff7778', jaw)
ball('Upper beak', (0, -1.158, -0.23), (0.305, 0.264, 0.217), 'ffbc13', head, taper=0.31)
for i in [-1, 1]:
    ball('Nostril', (0.103 * i, -1.379, -0.113), (0.026, 0.015, 0.018), 'cf670e', head)


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

b.ops.object.camera_add(location=(0, -13, 4.1))
cam = b.context.object
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 4.78
aim(cam, (0, 0, 2.095))
s.camera = cam
for pos, w, size, c in [((-3.9, -5, 7.7), 580, 4.6, (1, 0.89, 0.73)), ((4, -3.3, 4), 265, 4, (0.68, 0.82, 1)), ((2, 2.4, 6), 750, 3, (1, 0.84, 0.59)), ((-3, 2, 3), 370, 3, (0.44, 0.68, 1))]:
    b.ops.object.light_add(type='AREA', location=pos)
    obj = b.context.object
    obj.data.energy = w
    obj.data.shape = 'DISK'
    obj.data.size = size
    obj.data.color = c
    aim(obj, (0, 0, 2))


def pose(name, t):
    a = 2 * pi * t
    chat = name == 'speak'
    listen = name == 'listen'
    cheer = name == 'joy'
    wave = name == 'wave'
    body.location.z = 0.24 * max(0, sin(a)) ** 2 if cheer else 0.0
    body.rotation_euler.z = -0.165 if not listen else 0.18
    chest.scale.z = 1 + 0.016 * sin(a)
    head.rotation_euler.y = (-0.19 if listen else 0.04) + 0.055 * cos(a)
    head.rotation_euler.x = 0.04 + 0.036 * sin(a * (2 if chat else 1))
    for i, eye in enumerate(eyes):
        eye.scale.z = 1 - 0.94 * max(0, 1 - abs(t - 0.75) * 12)
        sign = 2 * i - 1
        up = cheer or ((wave or chat) and i == 1)
        wings[i].rotation_euler.y = -sign * (2.09 + 0.26 * sin(2 * a) if up else 0.34 + 0.075 * sin(a))
        wings[i].rotation_euler.x = 0.28 if not up else -0.16
    opened = 0.17 * (0.5 + 0.5 * sin(a * 3)) if chat else 0.131 if cheer else 0.038
    jaw.location.z = -0.346 - opened
    gape.scale.z = 0.133 + opened * 0.67
    gape.location.z = -0.317 - opened * 0.48
    for ob in [jaw, gape, head, body, chest] + eyes + wings:
        for path in ('location', 'scale', 'rotation_euler'):
            ob.keyframe_insert(data_path=path)

s.render.fps = 12
names = ['wave', 'speak', 'idle', 'listen', 'joy']
s.frame_end = 60
for idx, name in enumerate(names):
    for frame in range(12):
        s.frame_set(idx * 12 + frame + 1)
        pose(name, frame / 12)
s.frame_set(1)
b.ops.wm.save_as_mainfile(filepath=str(destination))
