"""Shared Blender stage and rounded modelling primitives for the Yappo cast."""
import bpy as b
from mathutils import Vector

b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = 16
s.cycles.adaptive_threshold = 0.13
s.cycles.adaptive_min_samples = 5
s.render.use_persistent_data = True
s.cycles.max_bounces = 3
s.cycles.diffuse_bounces = 1
s.cycles.glossy_bounces = 2
s.cycles.use_denoising = False
s.render.resolution_x = s.render.resolution_y = 360
s.render.resolution_percentage = 100
s.render.film_transparent = True
s.render.image_settings.file_format = 'PNG'
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
s.world = b.data.worlds.new('Sky')
s.world.color = (0.31, 0.36, 0.51)
s.view_settings.exposure = -0.18
mats = {}

# Object-space nap stays attached to the fur, even on a rotating head or waving paw.
PLUSH = {"Head", "Body", "Leg", "Foot", "Paw", "Arm", "Tail", "Tip", "Ear", "Inner ear",
         "Muzzle", "Chest", "Tuft", "Brow", "Fluff", "Bib", "Face", "Feather", "Coverts",
         "Wing tip", "Bib feathers", "Crest", "Scarf", "Knot", "Band", "Cushion", "Tabby"}


def surface(tree, shader, color, textile):
    nodes, link = tree.nodes, tree.links.new
    uv = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 46 if textile else 32
    noise.inputs["Detail"].default_value = 2.0
    link(uv.outputs["Generated"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .33 if textile else .22
    bump.inputs["Distance"].default_value = .009
    link(noise.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], shader.inputs["Normal"])
    ramp = nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.position, hi.position = .17, .82
    lo.color = tuple(v * f for v, f in zip(color, (.53, .49, .62))) + (1,)
    hi.color = tuple(v * 1.24 for v in color[:3]) + (1,)
    link(noise.outputs["Fac"], ramp.inputs["Fac"])
    link(ramp.outputs[0], shader.inputs["Base Color"])
    shader.inputs["Sheen Weight"].default_value = .22 if textile else .14
    shader.inputs["Roughness"].default_value = .66


def mat(h, part=""):
    kind = "knit" if part in {"Scarf", "Knot", "Band", "Cushion"} else "nap" if part in PLUSH else "smooth"
    key = (h, kind)
    if key in mats:
        return mats[key]
    m = b.data.materials.new(h)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = tuple(((int(h[i:i + 2], 16) / 255) ** 2.2 for i in [0, 2, 4])) + (1,)
    p.inputs['Roughness'].default_value = 0.21 if h in ('141431', 'fffef3') else 0.45
    if h in ('141431','353161','252048','254481','442345','334864'):
        p.inputs['Roughness'].default_value = 0.16
        p.inputs['Coat Weight'].default_value = 0.28
    elif h in ('ffbf30','ef9942','ffbd22'):
        p.inputs['Metallic'].default_value = 0.32
        p.inputs['Roughness'].default_value = 0.26
    else:
        p.inputs['Sheen Weight'].default_value = 0.12
        p.inputs['Sheen Roughness'].default_value = 0.56
    if h == 'fffef3':
        p.inputs['Emission Color'].default_value = (1, 1, 0.95, 1)
        p.inputs['Emission Strength'].default_value = 0.6
    if kind != "smooth":
        surface(m.node_tree, p, tuple(p.inputs["Base Color"].default_value), kind == "knit")
    mats[key] = m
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
    obj.data.materials.append(mat(h, name))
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

def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()

b.ops.object.camera_add(location=(0, -13, 4.1))
cam = b.context.object
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 4.78
aim(cam, (0, 0, 2.095))
s.camera = cam
for pos, w, size, c in [((-3.9, -5, 7.7), 610, 4.3, (1, 0.89, 0.73)), ((4, -3.3, 4), 205, 4, (0.68, 0.82, 1)), ((2, 2.4, 6), 895, 2.5, (1, 0.84, 0.59)), ((-3, 2, 3), 375, 3, (0.41, 0.53, 1))]:
    b.ops.object.light_add(type='AREA', location=pos)
    obj = b.context.object
    obj.data.energy = w
    obj.data.shape = 'DISK'
    obj.data.size = size
    obj.data.color = c
    aim(obj, (0, 0, 2))



def animate(pose, destination):
    s.render.fps = 12
    names = ['wave', 'speak', 'idle', 'listen', 'joy']
    s.frame_end = 12 * len(names)
    for idx, name in enumerate(names):
        for frame in range(12):
            s.frame_set(idx * 12 + frame + 1)
            pose(name, frame / 12)
    s.frame_set(1)
    b.ops.wm.save_as_mainfile(filepath=str(destination))
