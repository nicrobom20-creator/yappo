"""Small enamel compass for the map. Render in Blender background mode with -- output.png."""
from math import cos, sin, pi
from pathlib import Path
import sys
import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run blender -b -P model-compass.py -- output.png")
out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
out.parent.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, s
from character_finish import ball, coat

s.camera.location = (0, -12, 3.28)
aim(s.camera, (0, 0, -.076))
s.camera.data.ortho_scale = 4.12
s.render.resolution_x, s.render.resolution_y = 768, 288
s.cycles.samples = 12


def disk(radius, height, z, bevel, color):
    bpy.ops.mesh.primitive_cylinder_add(vertices=144, radius=radius, depth=height, location=(0,0,z))
    obj = bpy.context.object
    rolled = obj.modifiers.new("Round lip", "BEVEL")
    rolled.segments, rolled.width = 6, bevel
    obj.modifiers.new("Flat enamel", "WEIGHTED_NORMAL")
    coat(obj, color, "glaze")


def ring(radius, thick, z, color):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=thick, major_segments=144,
                                   minor_segments=18, location=(0,0,z))
    ob = bpy.context.object
    for face in ob.data.polygons:
        face.use_smooth = True
    coat(ob,color,"glaze")


disk(1.81, .21, -.193, .092, "172053")
ring(1.76, .037, -.248, "f3a332")
disk(1.94, .19, -.05, .079, "ffaa32")
ring(1.888, .065, .015, "ffde7b")
disk(1.78, .096, .039, .04, "2653a0")
ring(1.682, .022, .08, "98ddf4")
ring(1.336, .023, .087, "58b8ed")
disk(1.302, .04, .072, .018, "1b397d")
for i in range(32):
    a = 2*pi*i/32
    major = i % 4 == 0
    bead = ball("Bearing", (1.51*sin(a),1.51*cos(a),.101), (.042 if major else .019,
                .119 if major else .063,.023), "ffdc74" if major else "80dbff", sheen="glow")
    bead.rotation_euler.z = -a
for i in range(8):
    a = 2*pi*i/8
    foot = ball("Compass rose", (.753*sin(a),.753*cos(a),.099), (.135,.49,.014),
                "557ec4" if i%2 else "6bccff")
    foot.rotation_euler.z = -a
for x in (-.98,-.54,0,.54,.98):
    y = -(1.82**2-x*x)**.5
    ball("Stud", (x,y,-.178), (.045,.045,.045), "ffbf47", sheen="glaze")
s.render.filepath = str(out)
bpy.ops.render.render(write_still=True)
