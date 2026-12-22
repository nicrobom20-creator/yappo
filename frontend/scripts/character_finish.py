"""Soft painted surfaces, face rig and studio lighting for Yappo's Blender cast."""
from math import cos, sin, sqrt, pi
import bpy
from studio_rig import s, root, arc as rig_arc, ball as rig_ball, aim, animate as save_loops

# We paint in sRGB and render in scene linear. No post-process bloom over the alpha.
s.view_settings.view_transform = "Standard"
s.view_settings.look = "None"
s.view_settings.exposure = 0
s.render.resolution_x = s.render.resolution_y = 416
s.cycles.samples = 7
s.cycles.use_adaptive_sampling = False
s.cycles.max_bounces = 0
s.render.filter_size = 1.15
s.camera.location = (0, -13, 3.35)
aim(s.camera, (0, 0, 2.095))
s.camera.data.ortho_scale = 4.77
for light in s.objects:
    if light.type == "LIGHT":
        light.hide_render = True

materials = {}


def rgb(h):
    if not isinstance(h, str):
        return h
    return tuple((int(h[i:i+2], 16)/255)**2.2 for i in (0, 2, 4)) + (1,)


def mix(lo, hi, t):
    return tuple(a + (b-a)*t for a, b in zip(rgb(lo), rgb(hi)))


def smooth(lo, hi, x):
    t = min(1., max(0., (x-lo)/(hi-lo)))
    return t*t*(3-2*t)


def finish(tint, sheen="velvet"):
    key = tint, sheen
    if key in materials:
        return materials[key]
    m = bpy.data.materials.new(f"{sheen} {tint}")
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    link = tree.links.new
    def node(kind):
        return tree.nodes.new("ShaderNode"+kind)

    def put(value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            link(value, socket)
        else:
            socket.default_value = rgb(value)

    def combine(method, a, b, weight=1.):
        n = node("MixRGB")
        n.blend_type = method
        for item, port in zip((weight, a, b), n.inputs):
            put(item, port)
        return n.outputs[0]

    def ramp(source, stops):
        n = node("ValToRGB")
        r = n.color_ramp
        r.interpolation = 'B_SPLINE'
        first, last = r.elements
        first.position, first.color = stops[0][0], rgb(stops[0][1])
        last.position, last.color = stops[-1][0], rgb(stops[-1][1])
        for pos, hue in stops[1:-1]:
            r.elements.new(pos).color = rgb(hue)
        link(source, n.inputs[0])
        return n.outputs[0]

    def normal_dot(direction):
        n = node("VectorMath")
        n.operation = "DOT_PRODUCT"
        link(normal, n.inputs[0])
        n.inputs[1].default_value = direction
        return n.outputs["Value"]

    def scalar(mode, x, y):
        n = node("Math")
        n.operation = mode
        put(x, n.inputs[0])
        put(y, n.inputs[1])
        return n.outputs[0]

    normal = node("NewGeometry").outputs["Normal"]
    if tint == "paint":
        attr = node("VertexColor")
        attr.layer_name = "Coat"
        base = attr.outputs[0]
    else:
        base = tint
    if sheen == "glow":
        color = base
    elif sheen == "ink":
        # A soft reflection in the top of the eye and a coloured iris at the bottom.
        level = node("SeparateXYZ")
        link(node("TexCoord").outputs["Generated"], level.inputs[0])
        color = ramp(level.outputs["Z"], [(0.,tint),(.06,tint),(.32,"341e32"),(.45,"1e1327"),
                                          (.63,"211930"),(.89,"674a65"),(1.,"987c8a")])
    else:
        # Softbox from upper left, warm bounce under the chin, cool rear edge.
        keylight = scalar("ADD", .50, scalar("MULTIPLY", .5, normal_dot((-.47, -.57, .674))))
        tone = ramp(keylight, [(0., "703e79"),(.18,"845e8f"),(.34,"9f96aa"),(.58,"d6c6d3"),
                               (.79,"fff9f3"),(1.,(1.29,1.17,1.04,1))])
        color = combine("MULTIPLY", base, tone)
        occlusion = node("AmbientOcclusion")
        occlusion.inputs["Distance"].default_value = .38
        occlusion.samples = 6
        color = combine("MULTIPLY", color, combine("MIX", "57224b", "ffffff", occlusion.outputs["AO"]), .68)
        rim = ramp(node("LayerWeight").outputs["Facing"], [
            (0., "000000"),(.54,"020100"),(.83,"573b4f"),(1.,"ad97dc")])
        color = combine("ADD", color, rim, .44)
        for direction, hue in [((.84,.24,.48),"ffcb81"), ((-.84,.29,.45),"aaddff")]:
            band = scalar("POWER", scalar("MAXIMUM", 0., normal_dot(direction)), 5.)
            color = combine("ADD", color, hue, scalar("MULTIPLY", band, 1.07))
        highlight = scalar("MAXIMUM", 0., normal_dot((-.286,-.807,.518)))
        shine = sheen == "glaze"
        color = combine("ADD", color, "fff4e0",
                        scalar("MULTIPLY", scalar("POWER", highlight, 62. if shine else 14.), .34 if shine else .067))
    emit = node("Emission")
    put(color, emit.inputs[0])
    link(emit.outputs[0],node("OutputMaterial").inputs[0])
    # Arrange a readable graph when the source scene is opened in Blender.
    depth = {}
    def place(n, row):
        if depth.get(n,-1) >= row:
            return
        depth[n] = row
        for inp in n.inputs:
            for connection in inp.links:
                place(connection.from_node, row+1)
    place(next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
    count = {}
    for n, col in depth.items():
        n.location = (400-300*col, -360*count.get(col,0))
        count[col] = count.get(col,0)+1
    materials[key] = m
    return m


def coat(ob, tint, sheen):
    ob.data.materials.clear()
    ob.data.materials.append(finish(tint, sheen))
    return ob


def ball(name, loc, scale, h, parent=None, ry=0, taper=0, *, sheen="velvet", paint=None, sculpt=None):
    if paint or sculpt:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=176 if paint else 80, ring_count=112 if paint else 48)
        ob = bpy.context.object
        ob.name, ob.parent, ob.location, ob.scale = name, parent, loc, scale
        ob.rotation_euler.y = ry
        if paint:
            layer = ob.data.color_attributes.new(name="Coat", domain="POINT", type="FLOAT_COLOR")
        for v in ob.data.vertices:
            x, y, z = v.co
            p = (x*(1+z*taper), y*(1+z*taper), z)
            if sculpt:
                p = sculpt(*p)
            v.co = p
            if paint:
                layer.data[v.index].color = rgb(paint(*p))
        for p in ob.data.polygons:
            p.use_smooth = True
        return coat(ob, "paint" if paint else h, sheen)
    return coat(rig_ball(name, loc, scale, "eeeeee", parent, ry, taper), h, sheen)


def arc(name, points, radius, hue, parent, *, sheen="velvet"):
    # Give curved strokes round ends with exactly the same material.
    first = len(bpy.context.scene.objects)
    curve = rig_arc(name, points, radius, "eeeeee", parent)
    for ob in list(bpy.context.scene.objects)[first:]:
        coat(ob, hue, sheen)
    return curve


def blush(color, x, z, center, width=.168):
    dx, dz = x - center[0], z - center[1]
    d = (dx/width)**2 + (dz/.108)**2
    return mix(color, "ff7478", .79*smooth(1.74,.01,d))


def eyes(head, x, y, z, iris="945036", size=1., tilt=.16, brows="76433a"):
    pairs = []
    for side in (-1, 1):
        mount = root("Look", (side*x, y, z), head)
        mount.rotation_euler.z = tilt*side
        mount.scale = (size,)*3
        eye = root("Open eyes", (0, 0, 0), mount)
        lid = root("Happy lids", (0, -.048, 0), mount)
        pairs.append((eye, lid))
        ball("Eye", (0, 0, 0), (.173,.080,.222), iris, eye, sheen="ink")
        ball("Softbox", (-.057,-.073,.086), (.061,.016,.064), "fffefd", eye, sheen="glow")
        ball("Spark", (.061,-.078,-.027), (.027,.009,.027), "ffecd1", eye, sheen="glow")
        arc("Lid", [(-.139,0,-.024),(-.082,-.006,.052),(0,-.01,.077),
                    (.082,-.006,.052),(.139,0,-.024)], .035, "321b29", lid, sheen="glow")
        if brows:
            ball("Brow", (0,.081,.345), (.107,.038,.033), brows, mount, .1*side,
                 sculpt=lambda x,y,z: (x,y,z-.66*x*x))
    return pairs


def expression(pairs, name, t):
    # Hide the inactive pieces inside the skull. No flattening the whites on a blink.
    closed = name == "joy" or (name in {"idle","listen"} and abs(t-.75)<.02)
    for eye, lid in pairs:
        for obj, show in ((eye, not closed), (lid, closed)):
            obj.location.y = (-.045 if obj == lid else 0) if show else .42
            obj.keyframe_insert(data_path="location")


def animate(pose, destination):
    def keyed_pose(name, t):
        pose(name, t)
        if name == "joy" and t > .9:
            # One exposure per rendered frame, including the switch between lids and eyes.
            for obj in s.objects:
                if obj.animation_data and obj.animation_data.action:
                    for curve in obj.animation_data.action.fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation = 'CONSTANT'
    save_loops(keyed_pose, destination)
