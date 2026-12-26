"""Regenerate the static admin illustration with Blender 4.3 from the project root.
blender -b -t 3 -P tools/admin_orbit.py
"""
from math import cos, sin, tau
import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 120
scene.cycles.use_denoising = False
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 480
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "WEBP"
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.quality = 92
scene.render.filepath = "frontend/public/admin-orbit.webp"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Very High Contrast"
scene.world = bpy.data.worlds.new("Midnight")
scene.world.color = (.055, .074, .063)

def material(name, color, metal, rough, glow):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    for key, value in (("Base Color", color), ("Metallic", metal), ("Roughness", rough),
                       ("Coat Weight", .45), ("Emission Color", color), ("Emission Strength", glow)):
        shader.inputs[key].default_value = value
    return mat

shell = material("Citron", (.30, .65, .006, 1), .75, .24, .01)
edge = material("Rim", (.68, 1, .09, 1), .48, .18, .16)
dark = material("Jade", (.024, .17, .082, 1), .78, .16, 0)
# A single twist around the ring. Every blade has a thin polished edge.
for i in range(52):
    a = tau * i / 52
    obj_center = (1.43 * cos(a), 1.43 * sin(a), .18 * sin(2*a))
    bpy.ops.mesh.primitive_cube_add(size=2, location=obj_center)
    obj = bpy.context.object
    obj.scale = (.87, .036, .58)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler = (.24, a * .5 - .33, a)
    obj.data.materials.append(shell)
    obj.data.materials.append(edge)
    obj.data.materials.append(dark)
    for p in obj.data.polygons:
        if p.normal.x < -.5:
            p.material_index = 2
    bevel = obj.modifiers.new("Polished edges", 'BEVEL')
    bevel.width = .029
    bevel.segments = 4
    bevel.material = 1
    obj.modifiers.new("Normals", "WEIGHTED_NORMAL")

def aim(obj):
    obj.rotation_euler = (-Vector(obj.location)).to_track_quat('-Z', 'Y').to_euler()

for pos, size, energy, color in [
        ((-4,-3,6), 4, 530, (1,1,.75)), ((1,4,3), 3, 650, (.7,1,.6)),
        ((5,-1,-1), 2, 510, (.28,1,.65)), ((-3,1,-2), 3, 400, (.4,1,.6))]:
    bpy.ops.object.light_add(type="AREA", location=pos)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.shape = 'DISK'
    lamp.data.size = size
    lamp.data.color = color
    aim(lamp)
bpy.ops.object.camera_add(location=(4,-6,6))
cam = bpy.context.object
aim(cam)
cam.rotation_euler.rotate_axis("Z", -.62)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 5.3
scene.camera = cam
bpy.ops.render.render(write_still=True)
