"""Travel trunk, padlock and trail tokens. Run blender -b -P model-treasures.py -- output-dir."""
from math import cos, sin, pi
from pathlib import Path
import sys
import bpy as b

if not b.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode with an output directory after --")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, arc, ball, mat, root, s

gold, honey = 'ffbf30', 'e5841e'
navy, blue, teal, ink = '153075', '3866dc', '28dda4', '171431'
light = 'ffeb8a'
s.cycles.samples = 32
s.render.resolution_x = s.render.resolution_y = 512
s.view_settings.exposure = .04
s.camera.location = (3.4, -10, 5.57)
aim(s.camera, (0, 0, 1.86))
s.camera.data.ortho_scale = 5.15
for color in [gold, light, honey]:
    p = mat(color).node_tree.nodes.get('Principled BSDF')
    p.inputs['Metallic'].default_value = .59
    p.inputs['Coat Weight'].default_value = .22

def box(name, pos, dimensions, color, r, parent):
    b.ops.mesh.primitive_cube_add(size=1)
    ob = b.context.object
    ob.dimensions = dimensions
    b.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.location, ob.parent, ob.name = pos, parent, name
    ob.data.materials.append(mat(color))
    bevel = ob.modifiers.new("Rolled edges", "BEVEL")
    bevel.width, bevel.segments = r, 7
    ob.modifiers.new("Polished surface", "WEIGHTED_NORMAL")
    return ob

def disc(parent, pos, radius, depth, color):
    b.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth)
    ob = b.context.object
    ob.location, ob.parent = pos, parent
    ob.data.materials.append(mat(color))
    bevel = ob.modifiers.new("Rolled edges", "BEVEL")
    bevel.width, bevel.segments = min(depth*.38, .06), 5
    ob.modifiers.new("Normals", "WEIGHTED_NORMAL")

def coin(parent, pos, rotation):
    mount = root('Coin', pos, parent)
    mount.rotation_euler = rotation
    disc(mount, (0, 0, 0), .354, .115, gold)
    disc(mount, (0, 0, .057), .278, .028, honey)
    for i in range(5):
        a = i*2*pi/5
        ob = ball('Star', (.098*sin(a), .098*cos(a), .081), (.067, .141, .036), light, mount)
        ob.rotation_euler.z = -a

def render(name):
    s.render.filepath = str(out / (name + ".png"))
    b.ops.render.render(write_still=True)

trunk = root("Night train", (0, 0, 0))
box("Bottom", (0, 0, .675), (3.47, 2.26, .32), honey, .145, trunk)
box("Gold edge", (0, 0, .819), (3.51, 2.31, .19), gold, .092, trunk)
box("Indigo leather", (0, 0, 1.41), (3.32, 2.14, 1.211), navy, .168, trunk)
box("Lining", (0, 0, 2), (3.37, 2.21, .155), gold, .07, trunk)
box("Velvet", (0, 0, 2.05), (3.07, 1.92, .1), ink, .04, trunk)
lid = root("Hinge", (0, 1.04, 2.075), trunk)
box("Travel trunk", (0, -1.04, .402), (3.35, 2.16, .887), blue, .32, lid)
box("Lid edge", (0, -1.04, .082), (3.47, 2.26, .186), gold, .09, lid)
box("Lid lining", (0, -1.04, -.005), (3.119, 1.972, .116), navy, .05, lid)
for side in [-1, 1]:
    box("Brass band", (side*1.155, 0, 1.43), (.325, 2.241, 1.21), honey, .068, trunk)
    box("Gold band", (side*1.155, -.02, 1.433), (.25, 2.241, 1.22), gold, .057, trunk)
    box("Band", (side*1.155, -1.04, .455), (.334, 2.2, .872), gold, .136, lid)
    for z in [1.046, 1.777]:
        ball("Stud", (side*1.16, -1.14, z), (.067, .036, .067), light, trunk)
    for i in range(7):
        box("Stitch", (side*(i*.135+.122), -1.076, 1.09), (.071, .021, .021), gold, .007, trunk)
    for face in [-1, 1]:
        box("Corner", (side*1.489, .92*face, .816), (.53, .556, .538), gold, .14, trunk)
    arc("Handle", [(side*1.71, -.427, 1.56), (side*1.866, -.365, 1.288),
                   (side*1.866, .365, 1.288), (side*1.71, .427, 1.56)], .081, gold, trunk)
    ball("Button", (side*1.711, -.43, 1.56), (.122, .131, .129), gold, trunk)
arc("Carry", [(-.54, -1, .85), (-.432, -1, 1.151), (.432, -1, 1.151), (.54, -1, .85)], .11, honey, lid)
box("Clasp", (0, -1.154, 1.784), (.814, .259, .828), gold, .119, trunk)
box("Clasp enamel", (0, -1.289, 1.784), (.586, .124, .589), navy, .06, trunk)
ball("Emerald", (0, -1.355, 1.784), (.198, .112, .205), teal, trunk)
render("trunk")
lid.rotation_euler.x = -1.34
for k in range(8):
    for j in range(3):
        coin(trunk, (-1.282+k*.383, -.715+j*.47, 2.15+.095*cos(k)+.08*j),
             (.51+.39*sin(k*2+j), .446*sin(k+j), .625*k))
for i, (x, z) in enumerate([(-.823, 2.84), (.09, 3.471), (.831, 3.008), (.216, 2.652)]):
    coin(trunk, (x, -.501, z), (1.096, .234*i-.61, -.24))
render("trunk-open")
for ob in s.objects:
    if ob.type in ('MESH', 'CURVE'):
        ob.hide_render = True

s.camera.location = (1.92, -10, 3.23)
aim(s.camera, (0, 0, 2.06))
s.camera.data.ortho_scale = 4.12
lock = root("Next lesson", (0, 0, 0))
arc("Shackle", [(-.976, 0, 1.81), (-.97, 0, 2.854), (-.689, 0, 3.357), (0, 0, 3.608),
                (.689, 0, 3.357), (.97, 0, 2.854), (.976, 0, 1.81)], .24, light, lock)
box("Padlock", (0, 0, 1.413), (3.203, 1.232, 2.178), honey, .424, lock)
box("Enamel", (0, -.278, 1.48), (3.132, .893, 2.111), gold, .453, lock)
ball("Keyhole", (0, -.703, 1.723), (.396, .101, .397), ink, lock)
box("Keyhole", (0, -.746, 1.278), (.38, .144, .716), ink, .07, lock)
render("padlock")
for ob in s.objects:
    if ob.type in ('MESH', 'CURVE'):
        ob.hide_render = True
coin(None, (0, 0, 2), (1.39, .361, -.15))
s.camera.data.ortho_scale = .876
aim(s.camera, (0, 0, 2))
render("token")
