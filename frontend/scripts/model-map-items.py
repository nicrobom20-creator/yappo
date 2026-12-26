"""Editable Yappo trail miniatures, rendered for the circular map buttons.

From the repository root with Blender 4.3:
blender -b -t 2 --python-exit-code 1 -P frontend/scripts/model-map-items.py -- \
    /path/to/models frontend/public/journey [book cards puzzle mic headphones backpack]
"""
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError(__doc__)
source, target, *selection = sys.argv[sys.argv.index("--") + 1:]
models, images = Path(source).resolve(), Path(target).resolve()
for folder in (models, images):
    folder.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, arc, ball, mat, root, s

s.render.resolution_x = s.render.resolution_y = 256
s.render.threads_mode = "FIXED"
s.render.threads = 2
s.render.image_settings.file_format = "WEBP"
s.render.image_settings.color_mode = "RGBA"
s.render.image_settings.quality = 92
s.cycles.samples = 128
s.cycles.adaptive_min_samples = 48
s.cycles.adaptive_threshold = .03
s.cycles.max_bounces = 2
s.view_settings.view_transform = "Khronos PBR Neutral"
s.view_settings.look = "None"
s.view_settings.exposure = -.44
bpy.context.preferences.filepaths.save_version = 0

GOLD, AMBER, LEMON = "ffb82c", "ed751c", "ffde72"
CREAM, WHITE = "ffefcc", "fffdfa"
INK, NAVY, BLUE, SKY = "16142f", "283570", "375cf5", "75ecff"
TEAL, MINT, DEEP = "0baca4", "42efb1", "115769"
RED, CORAL = "ce2042", "ff4d4a"


def softboxes():
    # Two tall softboxes add narrow window reflections on lacquer and brass.
    for light in s.objects:
        if light.type == "LIGHT":
            aim(light, (0,0,0))
    for pos, energy, size in [((-3.5,-4,1.3),146,2.1), ((4.8,-1.9,1.1),95,2)]:
        bpy.ops.object.light_add(type="AREA", location=pos)
        light = bpy.context.object
        light.name = "Strip light"
        light.data.energy = energy
        light.data.shape = "RECTANGLE"
        light.data.size, light.data.size_y = size*.38, size
        aim(light, (0,0,0))
    bpy.ops.object.light_add(type="AREA", location=(0,-4,-1.7))
    bounce = bpy.context.object
    bounce.name = "Table bounce"
    bounce.data.energy, bounce.data.size = 46, 4
    bounce.data.color = (1,.84,.71)
    aim(bounce, (0,0,0))


def enamel(color):
    """Keep satin paper, glazed plastic and brass distinct under the same rig."""
    material = mat(color)
    shader = material.node_tree.nodes["Principled BSDF"]
    brass = color in (GOLD, AMBER, LEMON)
    satin = color in (INK, CREAM, "f9db9a", "e0ab6d", "6591b3")
    shader.inputs["Roughness"].default_value = .51 if satin else .27 if brass else .215
    shader.inputs["Metallic"].default_value = .38 if brass else 0
    shader.inputs["Coat Weight"].default_value = 0 if satin else .26
    shader.inputs["Specular IOR Level"].default_value = .18 if satin else .36
    shader.inputs["Sheen Weight"].default_value = .02
    return material


def rounded(obj, label, parent, color, radius):
    obj.name, obj.parent = label, parent
    if radius > 0:
        edge = obj.modifiers.new("Rolled edge", "BEVEL")
        edge.width, edge.segments = radius, 6
        edge.harden_normals = True
        obj.modifiers.new("Flat faces", "WEIGHTED_NORMAL")
    obj.data.materials.append(enamel(color))
    return obj


def block(label, parent, pos, size, color, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return rounded(obj, label, parent, color, bevel)


def disk(label, parent, pos, radius, depth, color, axis="z", bevel=.08):
    rotation = {"x": (0, pi/2, 0), "y": (pi/2, 0, 0), "z": (0, 0, 0)}
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth,
                                      location=pos, rotation=rotation[axis])
    return rounded(bpy.context.object, label, parent, color, min(bevel, depth*.47))


def slab(label, parent, outline, start, end, color, bevel, axis="y"):
    """Extrude a smooth-edged section drawn in face (XZ) or plan (XY) view."""
    n = len(outline)
    points = [(x, y, t) if axis == "z" else (x, -t, y)
              for t in (start, end) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces.extend((i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n))
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(label, mesh)
    s.collection.objects.link(obj)
    # Keep concave outlines and mirrored parts facing out.
    area = sum(x*outline[(i+1)%n][1]-y*outline[(i+1)%n][0]
               for i, (x, y) in enumerate(outline))
    if area < 0:
        mesh.flip_normals()
    rounded(obj, label, parent, color, bevel)
    # Only the border angles of the extrusion need bevels. Close samples
    # along a curve should not clamp that border to a hairline.
    obj.modifiers["Rolled edge"].use_clamp_overlap = False
    return obj


def star(parent, pos, radius, color):
    outline = [((radius if i%2 == 0 else .52*radius)*sin(i*pi/5),
                (radius if i%2 == 0 else .52*radius)*cos(i*pi/5)) for i in range(10)]
    obj = slab("Enamel star", parent, outline, 0, radius*.31, color, radius*.12)
    obj.location = pos
    return obj


def book(parent):
    # Pages bow up at the gutter. Ink strokes follow that same surface.
    def page(x):
        return -.11 - .393*sin(x*1.52) - .095*x

    block("Spine", parent, (0, .075, 0), (.38, .39, 2.67), RED, .18)
    for sign in (-1, 1):
        leaf = root("Book leaf", (0, 0, 0), parent)
        leaf.scale.x = sign
        cover = block("Vermilion cover", leaf, (.87, -.016, 0), (1.85, .23, 2.72), CORAL, .112)
        cover.rotation_euler.z = -.123
        for i in range(3):
            xs = [(.021 + (1.64-.03*i)*k/24) for k in range(25)]
            offset = (.209 - i*.104)
            strip = [(x, page(x)+offset) for x in xs]
            strip += [(x, page(x)+offset+.108) for x in reversed(xs)]
            half = 1.26-.029*i
            slab("Page block", leaf, strip, -half, half, ("e0ab6d", "f9db9a", CREAM)[i], .038, "z")
        for z, length in [(.72, 1.17), (.28, 1.30), (-.16, 1.30), (-.60, .98)]:
            if sign > 0 and z > 0:
                continue
            hue = CORAL if z > .6 else "6591b3"
            if sign > 0 and z < -.5:
                length = .71
            arc("Printed line", [(.295+(length-.295)*i/6,
                                  page(.295+(length-.295)*i/6)-.012, z) for i in range(7)],
                .077 if z > .6 else .051, hue, leaf)
        if sign > 0:
            star(leaf, (.78, -.54, .525), .49, GOLD)
            slab("Silk bookmark", leaf, [(.875,-.42), (1.35,-.42), (1.35,-2.09),
                                         (1.114,-1.855), (.875,-2.09)], .60, .695, RED, .039)
    parent.rotation_euler = (radians(-43), radians(9), radians(6))


def cards(parent):
    def card_face(label, card, w, h, start, end, r, color, bevel):
        outline = []
        for i, (x, y) in enumerate([(1,1), (-1,1), (-1,-1), (1,-1)]):
            for step in range(10):
                a = pi/2*(i+step/9)
                outline.append((x*(w/2-r)+r*cos(a), y*(h/2-r)+r*sin(a)))
        slab(label, card, outline, start, end, color, bevel)

    for name, pos, angle, hue in (
        ("Back", (-.53,.39,.16), -24, "8c6bff"),
        ("Middle", (-.18,.075,.09), -5, CORAL),
        ("Answer", (.29,-.263,-.06), 16, GOLD),
    ):
        card = root(name, pos, parent)
        card.rotation_euler.y = radians(angle)
        card_face("Card edge", card, 2.43,3.01,-.151,.151,.30,hue,.084)
        card_face("Letterpress", card, 2.14,2.73,.14,.19,.19,CREAM,.018)
        if name == "Answer":
            disk("Stamp", card, (0,-.234,.09), .868,.192,TEAL,"y")
            disk("Green enamel", card, (0,-.326,.09), .81,.108,"21d995","y")
            arc("Check", [(-.45,-.432,.09), (-.141,-.435,-.187)], .143, WHITE, card)
            arc("Check", [(-.141,-.435,-.187), (.459,-.432,.448)], .143, WHITE, card)
            for side in (-1,1):
                arc("Index",[(side*x,-.218,-1.098*side) for x in (.574,.862)],.07,AMBER,card)


def puzzle(parent):
    # Two positive tabs and two sockets drawn as one continuous outline.
    outline = []
    for side in range(4):
        angle = pi/2*side
        tab = 1 if side < 2 else -1
        edge = [(.95+.23*cos(i*pi/20), -.95+.23*sin(i*pi/20)) for i in range(-10,1)]
        # A rounded neck joins the tab to the straight edge in both directions.
        neck = [(.108*(1+cos(pi-i*.184)), -.588+.108*sin(pi-i*.184)) for i in range(11)]
        tip = []
        for i in range(39):
            a = -1.84 + 3.68*i/38
            tip.append((.27+.502*cos(a), .502*sin(a)))
        edge.extend((1.18+tab*x,z) for x,z in neck[:-1]+tip+[(x,-z) for x,z in neck[-2::-1]])
        outline.extend((x*cos(angle)-z*sin(angle), x*sin(angle)+z*cos(angle)) for x,z in edge)
    slab("Puzzle body", parent, outline, -.382,.179,"e75521",.096)
    slab("Honey enamel", parent, outline, .076,.449,GOLD,.092)
    arc("Glint", [(-.866,-.445,.671),(-.843,-.448,.848),(-.686,-.445,.904)],
        .061, "ffe9a4", parent)
    ball("Reflection",(-.463,-.45,.905),(.067,.048,.067),"ffe9a4",parent)
    parent.rotation_euler.y = radians(-15)


def mic(parent):
    disk("Base shadow", parent, (0,0,-1.82), .94,.24,RED)
    disk("Glossy foot", parent, (0,0,-1.694), .86,.285,CORAL,bevel=.13)
    disk("Foot trim", parent, (0,0,-1.552), .644,.069,LEMON)
    disk("Stem", parent, (0,0,-1.245), .269,.783,AMBER)
    disk("Neck", parent, (0,0,-1.114), .21,.532,GOLD)
    arc("Yoke", [(-1.138,0,.62), (-1.133,0,-.34), (-.908,0,-.807), (0,0,-.975),
                 (.908,0,-.807), (1.133,0,-.34), (1.138,0,.62)], .139, LEMON, parent)
    for side in (-1, 1):
        disk("Hinge", parent, (side*1.062,0,.53), .26,.583,AMBER,"x")
        disk("Hinge stud", parent, (side*1.336,0,.53), .184,.106,GOLD,"x")
    mic_head = root("Tilt", (0,0,.719), parent)
    mic_head.rotation_euler.x = -.208
    block("Golden shell", mic_head, (0,-.038,0), (1.846,1.52,2.477), GOLD,.716)
    block("Grille", mic_head, (0,-.375,.06), (1.523,.911,2.095), INK,.454)
    for i, half in enumerate([.644,.804,.84,.84,.804,.644]):
        z = (i-2.5)*.331+.058
        arc("Grille bar", [(-half,-.334,z), (-half*.79,-.67,z), (-half*.486,-.805,z),
                           (0,-.847,z), (half*.486,-.805,z), (half*.79,-.67,z),
                           (half,-.334,z)], .086, LEMON, mic_head)
    block("Spine", mic_head, (0,-.854,.045), (.207,.184,1.928), GOLD, .091)
    disk("On air", mic_head, (0,-.912,-.456), .221,.13,RED,"y")
    ball("Lamp", (0,-.99,-.454), (.154,.093,.154),CORAL,mic_head)
    ball("Lamp glint", (-.047,-1.069,-.392), (.043,.021,.043),WHITE,mic_head)
    parent.rotation_euler.y = radians(8)


def headphones(parent):
    # Concentric curved bands keep the headband broad even at 44 CSS pixels.
    def band(label, inner, outer, depth, half, hue, radius):
        section = []
        corners = [(outer-radius,depth-radius), (inner+radius,depth-radius),
                   (inner+radius,-depth+radius), (outer-radius,-depth+radius)]
        for i, (r,y) in enumerate(corners):
            for step in range(8):
                a = pi/2*(i+step/7)
                section.append((r+radius*cos(a), y+radius*sin(a)))
        n = len(section)
        angles = [half*(i/32-1) for i in range(65)]
        points = [(r*sin(a), y, r*cos(a)) for a in angles for r,y in section]
        faces = [(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n)
                 for j in range(len(angles)-1) for i in range(n)]
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(points,[],faces+[tuple(range(n)),tuple(reversed(range(len(points)-n,len(points))))])
        for face in mesh.polygons[:len(faces)]:
            face.use_smooth = True
        obj = bpy.data.objects.new(label,mesh)
        s.collection.objects.link(obj)
        rounded(obj,label,parent,hue,0)

    band("Headband", 1.494,1.914,.397,1.403,BLUE,.142)
    band("Headband cushion", 1.32,1.563,.354,1.275,"333480",.098)
    band("Top piping", 1.749,1.843,.419,1.403,SKY,.042)
    for side in (-1, 1):
        block("Slider", parent, (side*1.678,0,.156), (.487,.837,.523), GOLD,.135)
        ear = root("Driver", (1.526*side,0,-.584), parent)
        ear.rotation_euler.y = radians(14*side)
        ear.rotation_euler.z = radians(-18*side)
        ear.scale.z = 1.24
        for x, radius, width, shade in [
            (-.315,.679,.533,NAVY), (-.039,.739,.224,BLUE), (.126,.724,.249,LEMON),
            (.313,.704,.477,CORAL), (.555,.529,.103,RED), (.613,.426,.078,GOLD),
        ]:
            disk("Earpiece",ear,(side*x,0,0),radius,width,shade,"x",.239)
        disk("Cushion centre",ear,(-side*.569,0,0),.384,.038,INK,"x")
        medallion = star(ear, (side*.649,0,0),.326,CREAM)
        medallion.rotation_euler.z = pi/2*side
    parent.rotation_euler.y = radians(-12)


def backpack(parent):
    arc("Carry loop", [(-.414,.052,1.238), (-.356,.068,1.755), (0,.081,1.908),
                       (.356,.068,1.755), (.414,.052,1.238)],.152, AMBER, parent)
    for sign in (-1, 1):
        x = sign*.777
        arc("Shoulder strap", [(x,.081,1.241), (x,.961,.816), (x,1.091,-.671),
                               (x,.31,-1.25)], .196, DEEP, parent)
    block("Canvas", parent, (0,0,0), (2.74,1.687,3.182), TEAL,.73)
    block("Flap edge", parent, (0,-.571,.856), (2.54,.844,1.499), DEEP,.417)
    block("Fold", parent, (0,-.545,.967), (2.566,.927,1.357), MINT,.459)
    block("Base", parent, (0,-.037,-1.272), (2.56,1.653,.682), DEEP,.339)
    block("Front pocket", parent, (0,-.91,-.794), (2.144,.715,1.289), AMBER,.35)
    block("Pocket", parent, (0,-1.037,-.724), (2.058,.529,1.125), GOLD,.264)
    block("Zipper", parent, (0,-1.296,-.549), (1.63,.081,.099), "923e16",.039)
    pull = block("Pull", parent, (.532,-1.384,-.671), (.214,.134,.386), LEMON,.065)
    pull.rotation_euler.y = -.27
    for i in range(-3,4):
        block("Stitch", parent, (i*.216,-1.298,-.99), (.117,.034,.035),CREAM,.015)
    for sign in (-1,1):
        block("Pocket",parent,(1.34*sign,0,-.735),(.78,1.19,1.271),TEAL,.31)
        block("Rim",parent,(1.34*sign,0,-.237),(.818,1.157,.276),MINT,.134)
    disk("Bottle",parent,(1.381,.031,.113),.324,.902,BLUE)
    disk("Bottle cap",parent,(1.381,.031,.649),.25,.211,LEMON)
    for side in (-1,1):
        x = side*.748
        block("Leather tab", parent, (x,-.984,.316), (.29,.197,.942), AMBER,.096)
        block("Buckle", parent, (x,-1.098,.386), (.419,.159,.35), LEMON,.072)
        block("Clasp", parent, (x,-1.17,.392), (.199,.103,.119), "903811",.042)
    disk("Insignia",parent,(0,-1.036,.864),.409,.163,DEEP,"y")
    star(parent,(0,-1.145,.864),.321,LEMON)
    parent.rotation_euler.y = radians(-7)


def frame(yaw, pitch):
    """Fit the evaluated surface, with clearance for the circular button rim."""
    camera = s.camera
    camera.location = (10*sin(yaw), -10*cos(yaw), 10*sin(pitch))
    aim(camera, (0,0,0))
    bpy.context.view_layer.update()
    scene = bpy.context.evaluated_depsgraph_get()
    view = camera.matrix_world.inverted()
    points = []
    for item in s.objects:
        if item.type not in {"MESH", "CURVE"}:
            continue
        item = item.evaluated_get(scene)
        transform = view @ item.matrix_world
        points.extend((transform @ v.co).to_2d() for v in item.to_mesh().vertices)
        item.to_mesh_clear()
    low, high = (Vector([op(p[i] for p in points) for i in (0,1)]) for op in (min,max))
    middle = (low+high)*.5
    camera.location += camera.matrix_world.to_quaternion() @ middle.to_3d()
    span = max(high-low)
    radial = max((p-middle).length for p in points)
    camera.data.ortho_scale = max(span/.92, radial/.527)


softboxes()
views = [(book, -11, 9), (cards, 20, 12), (puzzle, 21, 21),
         (mic, 24, 10), (headphones, 27, 16), (backpack, 21, 14)]
unknown = set(selection) - {build.__name__ for build, _, _ in views}
if unknown:
    raise ValueError(f"Unknown map items: {sorted(unknown)}")
for build, yaw, pitch in views:
    if selection and build.__name__ not in selection:
        continue
    name = "map-" + build.__name__
    build(root(name, (0,0,0)))
    frame(radians(yaw), radians(pitch))
    s.render.filepath = f"//{name}.webp"
    bpy.ops.wm.save_as_mainfile(filepath=str(models / f"{name}.blend"), compress=True)
    s.render.filepath = str(images / f"{name}.webp")
    bpy.ops.render.render(write_still=True)
    for obj in list(s.objects):
        if obj.type in {"MESH", "CURVE", "EMPTY"}:
            bpy.data.objects.remove(obj, do_unlink=True)
