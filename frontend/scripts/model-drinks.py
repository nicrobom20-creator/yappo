"""Small porcelain props for the cafe lesson, rendered in the same rig as the cast."""
from math import cos, sin, pi
from pathlib import Path
import sys
import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run blender -b -P scripts/model-drinks.py -- output-directory")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, s
from character_finish import ball, coat

s.camera.location = (0, -11, 6.4)
aim(s.camera, (0, 0, .62))
s.camera.data.ortho_scale = 3.78
s.render.resolution_x = s.render.resolution_y = 512
s.cycles.samples = 18


def porcelain(name, profile, tint):
    vertices, faces = [], []
    n = 96
    for radius, z in profile:
        for i in range(n):
            angle = 2*pi*i/n
            vertices.append((radius*cos(angle), radius*sin(angle), z))
    for j in range(len(profile)-1):
        for i in range(n):
            a, b = j*n+i, j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(obj)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    obj.modifiers.new("Smooth porcelain", "SUBSURF").render_levels = 2
    coat(obj, tint, "glaze")


def line(name, points, width, tint):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = width
    curve.bevel_resolution = 5
    curve.use_fill_caps = True
    path = curve.splines.new('BEZIER')
    path.bezier_points.add(len(points)-1)
    for p, loc in zip(path.bezier_points, points):
        p.co = loc
        p.handle_left_type = p.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new(name, curve)
    s.collection.objects.link(ob)
    coat(ob, tint, "glaze")


for tea in (False, True):
    tint = "54c5a5" if tea else "ff7062"
    porcelain("Saucer", [(0,0),(.9,0),(1.6,.18),(1.7,.32),(1.64,.36),(1.47,.31),
                         (.96,.16),(.5,.15),(0,.15)], tint)
    porcelain("Gold trim", [(1.624,.346),(1.654,.366),(1.67,.34)], "ffbf49")
    porcelain("Cup", [(0,.14),(.57,.14),(.61,.2),(.61,.28),(.91,.42),(1.12,1.08),
                      (1.14,1.45),(1.08,1.49),(.99,1.44),(.94,.48),(.6,.32),(0,.32)], "fff7dd")
    porcelain("Rim", [(1.128,1.39),(1.14,1.435),(1.125,1.463)], "ffb032")
    porcelain("Drink", [(1.045,1.36),(.97,1.33),(0,1.33)], "dc670a" if tea else "65301a")
    side = -1 if tea else 1
    line("Handle", [(side*x,0,z) for x,z in [(1.02,1.13),(1.48,1.16),(1.55,.93),
                                           (1.36,.63),(.88,.52)]], .121, "fff6da")
    if tea:
        line("String", [(.2,0,1.34),(.4,-1.03,1.5),(.48,-1.05,1.17)], .017, "fff2c2")
        bpy.ops.mesh.primitive_cube_add(location=(.48,-1.058,.93))
        tag = bpy.context.object
        tag.dimensions = (.52,.11,.58)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        tag.rotation_euler.y = -.21
        mod = tag.modifiers.new("Edges", "BEVEL")
        mod.width, mod.segments = .05, 4
        coat(tag, "19ab76", "glaze")
        ball("Leaf motif",(.48,-1.127,.93),(.084,.014,.163),"e1ff95",ry=.51)
        for x,y,z,r in [(-.44,.15,1.355,-.9),(-.07,.3,1.4,.74)]:
            leaf = ball("Mint",(x,y,z),(.16,.33,.056),"86cd33")
            leaf.rotation_euler.z = r
    else:
        for i in range(3):
            r = .18 + .17*i
            line("Milk foam",[(r*sin(a)**3, r*(.8*cos(a)-.32*cos(2*a)-.13*cos(3*a)-.062*cos(4*a)),1.354)
                               for a in (2*pi*k/32 for k in range(33))],.041,"ffdea1")
        for i in (-1,1):
            bean = ball("Coffee bean",(i*.1,-1.03,.86),(.16,.055,.285),"8d492a",ry=.42)
            bean.rotation_euler.x = -.3
    s.render.filepath = str(out / ("tea.png" if tea else "coffee.png"))
    bpy.ops.render.render(write_still=True)
    for obj in list(s.objects):
        if obj.type in {"MESH", "CURVE"}:
            bpy.data.objects.remove(obj, do_unlink=True)
