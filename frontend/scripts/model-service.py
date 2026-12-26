"""London service props. From the repository root with Blender 4.3:

blender -b -t 2 --python-exit-code 1 -P frontend/scripts/model-service.py -- \
    /path/to/models frontend/public/journey

The blend files are self-contained. Their camera framing leaves the bottom
8% clear so both cutouts can sit on the same counter line in the Mini App.
"""
import sys
from math import cos, radians, sin, sqrt, tau
from pathlib import Path

import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError(__doc__)
models, images = [Path(p).resolve() for p in sys.argv[sys.argv.index("--") + 1:]]
for folder in (models, images):
    folder.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, s
from character_finish import ball, finish

s.render.resolution_x = s.render.resolution_y = 512
s.render.threads_mode = "FIXED"
s.render.threads = 2
s.render.image_settings.file_format = "WEBP"
s.render.image_settings.color_mode = "RGBA"
s.render.image_settings.quality = 91
s.cycles.samples = 24
bpy.context.preferences.filepaths.save_version = 0

teal = finish("079c96", "glaze")
ivory = finish("fff0cf", "glaze")
honey = finish("ffb447", "glaze")


def place(data, material):
    obj = bpy.data.objects.new(data.name, data)
    s.collection.objects.link(obj)
    data.materials.append(material)
    return obj


def turn(name, profile, surface, bands=()):
    """Revolve the section from base to top. Each band starts at a profile ring."""
    n = 96
    points = [(r*cos(i*tau/n), r*sin(i*tau/n), z) for r, z in profile for i in range(n)]
    faces = [(j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i)
             for j in range(len(profile)-1) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    obj = place(mesh, surface)
    for face in mesh.polygons:
        face.use_smooth = True
    for start, material in bands:
        mesh.materials.append(material)
        for face in mesh.polygons[start*n:]:
            face.material_index = len(mesh.materials)-1
    obj.modifiers.new("Soft edges", "SUBSURF").render_levels = 2


def handle():
    curve = bpy.data.curves.new("Loop handle", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .143
    curve.bevel_resolution = 6
    spline = curve.splines.new("BEZIER")
    path = [(1.13, 1.31, 1.18), (1.51, 1.41, 1), (1.75, 1.15, .95),
            (1.59, .77, .92), (1.20, .58, .94), (.87, .61, 1.18)]
    spline.bezier_points.add(len(path)-1)
    for point, (x, z, thickness) in zip(spline.bezier_points, path):
        point.co, point.radius = (x, 0, z), thickness
        point.handle_left_type = point.handle_right_type = "AUTO"
    place(curve, teal).rotation_euler.z = -.14


def milk_heart(radius, offset, z, material):
    # Filled rosetta layers in the plane of the coffee, with a rounded edge.
    foam = bpy.data.curves.new("Pour", "CURVE")
    foam.dimensions = "2D"
    foam.fill_mode = "BOTH"
    foam.bevel_depth = .006
    foam.bevel_resolution = 2
    path = foam.splines.new("POLY")
    path.points.add(95)
    path.use_cyclic_u = True
    for i, point in enumerate(path.points):
        a = i*tau/96
        y = .8*cos(a)-.32*cos(2*a)-.13*cos(3*a)-.062*cos(4*a)
        point.co = (radius*sin(a)**3, radius*y + offset, 0, 1)
    obj = place(foam, material)
    obj.location.z, obj.rotation_euler.z = z, -.16


def for_here():
    turn("Saucer", [(0, .04), (.66, .04), (.69, 0), (.81, 0), (.88, .04),
                    (1.45, .12), (1.7, .23), (1.74, .31), (1.69, .36), (1.64, .36),
                    (1.59, .35), (1.51, .32), (.86, .16), (.68, .16), (0, .16)],
         ivory, [(7, honey), (8, ivory), (9, teal), (10, ivory)])
    turn("Cappuccino bowl", [(0, .155), (.6, .155), (.66, .17), (.67, .22), (.68, .28),
                             (.72, .31), (1.13, .52), (1.26, 1.25), (1.26, 1.53),
                             (1.26, 1.57), (1.26, 1.61), (1.25, 1.68), (1.21, 1.71),
                             (1.12, 1.7), (1.1, 1.63), (1.09, 1.14), (.89, .38), (0, .38)],
         teal, [(3, honey), (4, teal), (8, honey), (9, teal), (10, ivory)])
    handle()
    # Reflected cafe window, following the curvature of the ceramic.
    for angle, r, z, width, length in [(-.774, 1.235, 1.28, .064, .134),
                                       (-.758, 1.214, 1.065, .038, .046)]:
        glint = ball("Window glint", (r*sin(angle), -r*cos(angle), z),
                     (width, .026, length), "b8ffdf", sheen="glow")
        glint.rotation_euler = (.14, .025, angle)
    cinnamon = finish("783613")
    crema = finish("c8762b")
    milk = finish("fff0ca")
    turn("Espresso", [(0, 1.45), (1.14, 1.45), (1.13, 1.6), (1.08, 1.58),
                      (1.02, 1.57), (.95, 1.57), (.84, 1.57), (0, 1.57)],
         cinnamon, [(3, crema), (5, cinnamon)])
    milk_heart(.77, .04, 1.577, milk)
    milk_heart(.58, .115, 1.583, cinnamon)
    milk_heart(.48, .17, 1.589, milk)
    for x, y, r in [(-.72, -.42, .047), (-.58, -.53, .028), (.64, -.58, .039)]:
        ball("Foam bubble", (x, y, 1.574), (r, r, .01), "c8762b")


def parrot():
    """Yappo's crest, beak and headphones as curved prints on the paper sleeve."""
    lime, peach, lemon = finish("a7ec49"), finish("ff6353"), finish("ffbc2f")
    navy, vanilla = finish("212448"), finish("fff2aa")

    def print_oval(name, ink, x, z, w, h, layer, tilt=0):
        # Conform each layer to the conical sleeve, including its centre.
        n = 64
        verts, faces = [], []
        for k in range(10):
            for i in range(n):
                u, v = w*k/9*cos(i*tau/n), h*k/9*sin(i*tau/n)
                px = x + u*cos(tilt) - v*sin(tilt)
                pz = 1.43 + z + v*cos(tilt) + u*sin(tilt)
                r = .882 + .106*pz + .005*layer
                verts.append((px, -sqrt(r*r-px*px), pz))
                if k:
                    a, b = k*n+i, k*n+(i+1)%n
                    faces.append((a-n, a, b, b-n))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        for poly in mesh.polygons:
            poly.use_smooth = True
        place(mesh, ink)

    print_oval("Headphones", navy, 0, 0, .516, .526, 1)
    print_oval("Crown", lime, 0, 0, .48, .47, 2)
    print_oval("Face", vanilla, 0, -.09, .418, .35, 3)
    for side in (-1, 1):
        print_oval("Earpad", peach, side*.498, -.032, .098, .195, 4)
        print_oval("Eye", navy, side*.188, -.04, .057, .09, 4)
        print_oval("Catchlight", ivory, side*.188-.018, -.009, .019, .025, 5)
        print_oval("Cheek", peach, side*.273, -.168, .062, .03, 4)
        print_oval("Crest", peach, side*.086, .497, .076, .175, 4, side*-.52)
    print_oval("Tuft", lemon, 0, .545, .08, .177, 5, -.16)
    print_oval("Chin", peach, 0, -.191, .085, .083, 4)
    print_oval("Beak", lemon, 0, -.126, .119, .073, 5)


def to_go():
    stock, sleeve = finish("ffefcc"), finish("079e96")
    lid = finish("193552", "glaze")
    turn("Paper cup", [(0, .065), (.72, .065), (.756, 0), (.802, 0), (.827, .047),
                       (.832, .125), (1.083, 2.57), (1.094, 2.61), (1.125, 2.625),
                       (1.17, 2.72), (1.125, 2.79), (1.06, 2.77), (.76, .12), (0, .12)], stock)
    turn("Sleeve", [(.883, .68), (.934, .64), (.955, .682), (.965, .78), (1.109, 2.14),
                    (1.12, 2.23), (1.097, 2.27), (1.048, 2.24), (.883, .68)],
         sleeve, [(1, honey), (2, sleeve), (5, honey), (6, sleeve)])
    parrot()
    turn("Travel lid", [(0, 2.76), (1.067, 2.76), (1.115, 2.65), (1.19, 2.65),
                        (1.2, 2.68), (1.205, 2.734), (1.2, 2.77), (1.17, 2.89),
                        (1.12, 2.907), (1.054, 2.907), (1.025, 2.946), (.943, 3.218),
                        (.866, 3.25), (.607, 3.25), (.542, 3.214), (.532, 3.102),
                        (.49, 3.07), (0, 3.07)], lid, [(4, honey), (5, lid)])
    ball("Sip lip", (0, -.733, 3.249), (.34, .135, .04), "193552", sheen="glaze")
    ball("Sip slot", (0, -.747, 3.284), (.26, .086, .022), "0e152c")


for name, build, angle, scale, bottom, center in [
    ("for-here", for_here, 29, 3.96, -.62, .075),
    ("to-go", to_go, 17, 4.23, -.235, 0),
]:
    build()
    height = (bottom + .42*scale)/cos(radians(angle))
    s.camera.location = (center, -10*cos(radians(angle)), height + 10*sin(radians(angle)))
    aim(s.camera, (center, 0, height))
    s.camera.data.ortho_scale = scale
    s.render.filepath = f"//{name}.webp"
    bpy.ops.wm.save_as_mainfile(filepath=str(models / f"{name}.blend"), compress=True)
    s.render.filepath = str(images / f"{name}.webp")
    bpy.ops.render.render(write_still=True)
    for obj in list(s.objects):
        if obj.type in {"MESH", "CURVE"}:
            bpy.data.objects.remove(obj, do_unlink=True)
