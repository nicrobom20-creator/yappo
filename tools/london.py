"""Render with blender -b -t 3 -P tools/london.py -- /tmp/london [all]"""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
out = Path(args[0])
out.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
scene.cycles.max_bounces = 2
scene.cycles.use_denoising = False
scene.render.resolution_x = 640
scene.render.resolution_y = 352
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.world = bpy.data.worlds.new("Twilight")
scene.world.color = (.13, .19, .45)
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
rng = random.Random(71)
palette = {}


def material(rgb, glow=0):
    if (rgb, glow) in palette:
        return palette[rgb, glow]
    m = bpy.data.materials.new(rgb)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    color = [pow(int(rgb[i:i+2],16)/255,2.2) for i in (0,2,4)] + [1]
    b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = .46
    b.inputs['Emission Color'].default_value = color
    b.inputs['Emission Strength'].default_value = glow
    palette[rgb, glow] = m
    return m


def part(loc, size, color, bevel=.05, shape="cube", glow=0, parent=None):
    if shape == "wheel":
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, rotation=(math.pi/2,0,0))
    elif shape == "ball":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12)
    elif shape == "roof":
        bpy.ops.mesh.primitive_cone_add(vertices=4, rotation=(0,0,math.pi/4))
    else:
        bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.location = loc
    obj.parent = parent
    if bevel and shape != "ball":
        f = obj.modifiers.new("Soft edges", 'BEVEL')
        f.width = bevel
        f.segments = 3
        obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
    obj.data.materials.append(material(color, glow))
    return obj


night, blue, warm, cream, red = '142341','365586','FFB84F','FFEFC0','E72538'
def lamp(x, y, z, energy, size, rgb):
    bpy.ops.object.light_add(type='AREA', location=(x,y,z))
    light = bpy.context.object
    light.data.energy = energy
    light.data.shape = 'DISK'
    light.data.size = size
    light.data.color = rgb
    light.rotation_euler = (Vector((0,0,2))-light.location).to_track_quat('-Z','Y').to_euler()


lamp(-5, -6, 9, 1550, 7, (1,.74,.62))
lamp(6, 1, 10, 1900, 6, (.55,.65,1))
lamp(-2, 4, 6, 950, 5, (1,.36,.19))
part((0,0,-.22),(35,40,.35),'39416B')
for i in range(-9,10):
    part((i*1.6,-2.3,-.03),(.9,.08,.02),cream)
part((0,3,.04),(32,3,.18),'898EB3')
part((0,13,6),(55,.3,25),'263678',glow=.36)
for i in range(75):
    part((rng.uniform(-13,10),12.8,rng.uniform(3,10)),(.04,.04,.04),cream,shape="ball",glow=3)
part((-8.1,12,5.4),(1.85,.3,1.85),cream,shape="ball",glow=2)
for i in range(-8,8):
    x = i * 1.65
    height = rng.uniform(2,5.2)
    part((x,8,height/2),(1.6,1.9,height),'303D70')
    for j in range(3):
        part((x-.48+j*.48,7,height-.7),(.18,.1,.52),warm,glow=rng.choice([.08,1.1]))
for i in range(-5,6):
    x = i*2.35
    h = rng.choice([2.4,2.95,3.2,3.45])
    part((x,4,h/2),(2.28,1.9,h),rng.choice(['6C629F','665480','467185','955768']))
    part((x,4,h),(2.32,2.1,.19),night)
    part((x+.4,4,h+.29),(.34,.38,.55),night)
    for dx in [-.7,0,.7]:
        for z in [.84,h-.65]:
            part((x+dx,3.03,z),(.39,.15,.68),warm,glow=rng.choice([.12,1,1.9]))
            part((x+dx,2.94,z),(.4,.05,.05),night,.01)
# Elizabeth Tower
x = 2.45
part((x,4,2.55),(1.28,1.55,5.1),'B97F4B')
for dx in [-.48,-.16,.16,.48]:
    part((x+dx,3.16,3),(.11,.14,4.7),cream)
part((x,4,5.5),(1.6,1.8,1.5),'A26338')
for z in [4.78,6.25,6.52]:
    part((x,4,z),(1.85,1.98,.14),'F2BA69')
part((x,4,7.23),(2.4,2.45,1.65),night,shape='roof')
part((x,4,8.05),(.09,.09,.75),warm,glow=1)
part((x,3,5.56),(1.22,.19,1.22),cream,shape='wheel',glow=1.6)
part((x,2.875,5.72),(.07,.08,.38),night)
part((x+.14,2.875,5.52),(.36,.08,.07),night).rotation_euler.y = .34
for x in [-6,-4,1.1,5,7.8]:
    part((x,2,.8),(.24,.24,1.6),night)
    part((x,2,1.76),(1.26,1.22,1.9),'187A71',shape='ball')
for x in [-7,-2.9,4.5,8]:
    part((x,1.57,1.6),(.1,.1,3),night)
    part((x,1.57,3.2),(.42,.42,.6),warm,glow=3)
    part((x,1.57,3.53),(.58,.58,.12),night)
# Double-decker, wheels roll one revolution per circumference.
bus = bpy.data.objects.new("London",None)
scene.collection.objects.link(bus)
def b(loc,size,color,bevel=.05,shape="cube",glow=0):
    return part(loc,size,color,bevel,shape,glow,bus)
b((0,0,1.41),(4.55,1.59,2.37),red,.25)
b((0,0,2.52),(4.4,1.57,.23),'FF5A45',.13)
b((0,0,1.45),(4.54,1.62,.11),cream)
b((0,0,.38),(4.62,1.65,.2),night)
for j in range(5):
    for z in [1.01,2.03]:
        xx = (j-2)*.84
        b((xx,-.795,z),(.7,.12,.64),night,.06)
        b((xx,-.86,z),(.55,.04,.49),rng.choice([warm,'87D0E8',cream]),.02,glow=.8)
for z in [1,2.02]:
    b((2.26,0,z),(.1,1.19,.67),night)
for y in [-.48,.48]:
    b((2.3,y,.58),(.12,.22,.21),cream,glow=4)
wheels = []
for xx in [-1.4,1.4]:
    for y in [-.77,.77]:
        b((xx,y,.39),(.88,.29,.88),'13152E',.05,'wheel')
        b((xx,y-.13,.39),(.5,.12,.5),cream,.04,'wheel')
        wheels.append(b((xx,y-.2,.39),(.31,.06,.12),red,.02))
bpy.ops.object.camera_add(location=(6,-20,7.3))
cam = bpy.context.object
cam.rotation_euler = (Vector((0,1,3.42))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 17
scene.camera = cam
for n in (range(96) if 'all' in args else [48]):
    x = (n-48)*.24
    bus.location = (x,0,0)
    for wheel in wheels:
        wheel.rotation_euler.y = x/.44
    scene.render.filepath = str(out/f"{n:03}.png")
    bpy.ops.render.render(write_still=True)
