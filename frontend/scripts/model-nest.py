"""Model the room behind Yappo in Blender 4.3.

blender -b -t 2 --python-exit-code 1 -P frontend/scripts/model-nest.py -- \
    /tmp/nest.blend frontend/public/journey/pet-room.webp [width]
"""
import bpy
import sys
import random
from math import cos, sin, pi
from pathlib import Path

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError(__doc__)
model, dest, *width = sys.argv[sys.argv.index("--")+1:]
model, dest = Path(model).resolve(), Path(dest).resolve()
if model.exists():
    raise ValueError("Choose a new Blender file")
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import s, mat, ball, arc, aim, root

rnd = random.Random(26)
for light in list(s.objects):
    if light.type == "LIGHT":
        bpy.data.objects.remove(light, do_unlink=True)
s.camera.location = (0, -19, 7.3)
s.camera.data.ortho_scale = 12
aim(s.camera, (0, 0, 3.3))
s.world.color = (.055, .074, .22)
s.render.film_transparent = False
s.view_settings.exposure = 0
s.render.threads_mode = "FIXED"
s.render.threads = 2
s.render.resolution_x = int(width[0]) if width else 1000
s.render.resolution_y = int(s.render.resolution_x * .8)
s.render.image_settings.file_format = "WEBP"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.quality = 94
s.cycles.samples = 104 if not width else 15
s.cycles.adaptive_min_samples = 12
s.cycles.adaptive_threshold = .033
s.cycles.max_bounces = 3
s.cycles.use_denoising = False

def shade(color, strength):
    shader = mat(color).node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value = shader.inputs['Base Color'].default_value
    shader.inputs['Emission Strength'].default_value = strength
    return color

def box(name, p, size, color, bevel=.05, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.parent, ob.location, ob.name = parent, p, name
    for v in ob.data.vertices:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    ob.data.materials.append(mat(color))
    if bevel:
        edge = ob.modifiers.new("Soft corner", "BEVEL")
        edge.width, edge.segments = bevel, 4
        ob.modifiers.new("Normal", "WEIGHTED_NORMAL")
    return ob

def lamp(pos, energy, color, size=1, target=None):
    bpy.ops.object.light_add(type="AREA" if target else "POINT", location=pos)
    ob = bpy.context.object
    ob.data.energy, ob.data.color = energy, color
    if target:
        ob.data.size = size
        aim(ob, target)
    else:
        ob.data.shadow_soft_size = size

def ring(name, p, radius, width, tint):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=width, location=p,
        major_segments=128, minor_segments=20, rotation=(pi/2,0,0))
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat(tint))
    for poly in ob.data.polygons:
        poly.use_smooth = True

amber, glow = shade("ffac38", 2.8), shade("ffe69b", 4)
twilight, evening, blue = shade("313392", .8), shade("ef7d74", .7), shade("5165cb", .55)
sky = box("Twilight", (0,8.2,2), (17,.24,16), twilight, 0)
tree = sky.data.materials[0].node_tree
location = tree.nodes.new("ShaderNodeTexCoord")
split = tree.nodes.new("ShaderNodeSeparateXYZ")
ramp = tree.nodes.new("ShaderNodeValToRGB")
tree.links.new(location.outputs["Generated"], split.inputs[0])
tree.links.new(split.outputs["Z"],ramp.inputs[0])
ramp.color_ramp.elements[0].position=.35
ramp.color_ramp.elements[0].color=(.98,.16,.12,1)
ramp.color_ramp.elements[1].position=.822
ramp.color_ramp.elements[1].color=(.008,.014,.107,1)
ramp.color_ramp.elements.new(.50).color=(.22,.13,.61,1)
ramp.color_ramp.elements.new(.635).color=(.029,.082,.39,1)
for key in ["Base Color","Emission Color"]:
    tree.links.new(ramp.outputs[0],tree.nodes.get('Principled BSDF').inputs[key])
# Looking out over the roofs from a round attic window.
ball("Moon", (2.1,7.84,4.5), (.55,.32,.55), glow)
for i in range(75):
    x,z = rnd.uniform(-4.3,4.3), rnd.uniform(1,6)
    r = rnd.uniform(.008,.04)
    ball("Star", (x,7.83,z), (r,r,r), glow)
for row, y in enumerate([7.4,6.6,5.6]):
    x = -5
    while x < 5:
        w = rnd.uniform(.46,.93)
        top = rnd.uniform(.5,2.1)-row*.54
        tint = rnd.choice(["384696","3b46a8",blue]) if row==0 else ["222052","111733"][row-1]
        box("House", (x,y,top-2), (w,.5,4), tint, .03)
        if rnd.random() < .48:
            box("Chimney",(x+.12,y,top),(.13,.25,.52),tint,.02)
        for floor in range(3):
            for side in (-.18,.18):
                if rnd.random()<.54:
                    box("Window",(x+w*side,y-.26,top-.24-.35*floor),(.095,.033,.15),rnd.choice([amber,evening,glow]),.012)
        x += w+.052
# An annulus in the wall plane keeps the opening clean at grazing angles.
count=128
mesh = bpy.data.meshes.new("Wall with round window")
vertices = [(r*cos(2*pi*i/count),3.94,3.05+r*sin(2*pi*i/count))
            for r in (3.99,13) for i in range(count)]
mesh.from_pydata(vertices,[],[(i,i+count,(i+1)%count+count,(i+1)%count) for i in range(count)])
mesh.update()
wall = bpy.data.objects.new("Wallpaper",mesh)
s.collection.objects.link(wall)
mesh.materials.append(mat(shade("27265d",.15)))
for side in (-1,1):
    for i in range(5):
        box("Wall stripe",(side*(4.38+i*.41),3.9,3.1),(.038,.03,10),"3a3272",.012)
ring("Outer cornice",(0,3.55,3.05),4.25,.285,"55325a")
ring("Gold reveal",(0,3.31,3.05),4.15,.064,"ffbf30")
ring("Window frame",(0,3.63,3.05),3.95,.15,"381f40")
for side in [-1,1]:
    box("Mullion",(side*2.83,3.86,3.05),(.106,.15,5.7),"381f40")
box("Crossbar",(0,3.91,4.375),(7.52,.17,.1),"381f40")
box("Sill",(0,3.27,1.52),(8.3,1,.26),"b65b40",.1)
for i in range(12):
    box("Desk", (0,4-i*.84,-.15),(15,.839,.30),rnd.choice(["bd6a46","c2744d","b96847"]),.039)
ball("Cushion",(0,0,.24),(3.10,2.24,.39),"253574")
ball("Cushion",(0,0,.36),(3.04,2.18,.33),"445ad0")
bpy.ops.mesh.primitive_torus_add(major_radius=3,minor_radius=.03,location=(0,0,.375),major_segments=128)
bpy.context.object.scale.y=.74
bpy.context.object.data.materials.append(mat("ffbf30"))
# Books and ribbon bookmarks.
for i,(tint,a) in enumerate([("293daa",.1),("e86e42",-.12),("109582",.07)]):
    book = root("Book",(-4.65+i*.075,.43,.235+i*.47))
    book.rotation_euler.z=a
    for side in (-1,1):
        box("Cover",(0,0,.195*side),(2.34,1.8,.081),tint,.038,book)
    box("Paper",(0,.05,0),(2.16,1.67,.365),"f1c592",.03,book)
    box("Spine",(-1.064,0,0),(.235,1.81,.47),tint,.106,book)
    box("Ribbon",(.54,-.808,-.02),(.17,.55,.033),"ffbf30",.012,book)
# A little tomato-red reading lamp.
ball("Foot",(-4.96,.77,1.47),(.59,.5,.122),"ffae2e")
arc("Brass", [(-4.96,.8,1.55),(-5.38,.8,3.1),(-4.71,.8,3.68),(-4.55,.8,3.34)],.09,"ffbf30",None)
bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=.855,radius2=.41,depth=.68,location=(-4.46,.8,3.17))
ob=bpy.context.object
ob.data.materials.append(mat("e24429"))
ob.rotation_euler.y=-.23
edge=ob.modifiers.new("Round","BEVEL")
edge.width,edge.segments=.09,6
ball("Bulb",(-4.36,.8,2.84),(.36,.34,.36),glow)
lamp((-4.05,.55,2.46),97,(1,.39,.066),.45)
# Potted plant, right-hand edge.
ball("Pot",(4.93,.7,.62),(.915,.85,.85),"005f7c",taper=.21)
ball("Rim",(4.93,.7,1.1),(1,.95,.18),"0e9fa8")
for k in range(13):
    a = rnd.uniform(-.92,1)
    length = rnd.uniform(.75,1.3)
    y = rnd.uniform(.3,1.3)
    ball("Leaf",(4.93+sin(a)*length,y,1.18+cos(a)*length),(.35,.235,length),
        rnd.choice(["0b945f","3bba65","60d970","149c89"]),ry=a)
def string_lights(y,tint):
    def festoon(x):
        return 6.93-.038*x*x
    arc("Cord",[(x,y,festoon(x)) for x in range(-7,8)],.028,tint,None)
    for i in range(-6,7):
        x=i*.99
        z=festoon(x)
        box("Socket",(x,y,z-.11),(.16,.18,.23),tint)
        ball("Light",(x,y,z-.28),(.128,.128,.145),amber if i%2 else glow)
        if i%2:
            lamp((x,y-.15,z-.41),14,(1,.48,.12),.33)
string_lights(3.1,"381f40")
lamp((4.8,1.1,3.3),72,(1,.47,.205),.8)
lamp((-2,-5.7,7),650,(1,.75,.49),6,(0,0,0))
lamp((4,-3.3,4),255,(.54,.71,1),4.5,(3,.2,1.4))
lamp((0,3.35,5),556,(.48,.55,1),4,(0,0,0))
s.render.filepath=str(dest)
bpy.ops.wm.save_as_mainfile(filepath=str(model),compress=True)
bpy.ops.render.render(write_still=True)
