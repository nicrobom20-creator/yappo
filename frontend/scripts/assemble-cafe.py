"""Combine the editable character and props for art review in Blender 4.3.

blender -b <yappo.blend> --python-exit-code 1 -P scripts/assemble-cafe.py -- <cafe-dir> <service-dir> <output.blend>
The Mini App uses the individual passes. No .blend file is served to a learner.
"""
import sys
from math import atan, pi
from pathlib import Path

import bpy

cafe, service, output = [Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]]
scene = bpy.context.scene
chest = scene.objects["Breath"]
scene.frame_set(1)


def mount(name, path=None, parent=None):
    collection = bpy.data.collections.new(name)
    scene.collection.children.link(collection)
    node = bpy.data.objects.new(name, None)
    collection.objects.link(node)
    node.parent = parent
    if path:
        # Append instead of linking so the resulting file is portable.
        with bpy.data.libraries.load(str(path)) as (source, target):
            target.objects = source.objects
        for child in target.objects:
            if child.type in {"MESH", "CURVE", "EMPTY"}:
                collection.objects.link(child)
                if child.parent is None:
                    child.parent = node
                    if child.name.startswith("Apron"):
                        # The isolated pass already has the actor's neutral twist.
                        child.rotation_euler.z = 0
    return node


mount("01 · Window", cafe / "window.blend")
actor = mount("02 · Barista")
actor.location = (0,-3.96,-.13)
actor.scale = (2.03,)*3
scene.objects["Yappo"].parent = actor
mount("03 · Apron", cafe / "apron.blend", chest)
counter = mount("04 · Counter", cafe / "counter.blend")
counter.location = (0,-9.41,.03)
counter.rotation_euler.x = atan(7/29)
for name, label, size, start, end in (("for-here","05 · For here",.95,30,48),
                                      ("to-go","06 · To go",.89,49,60)):
    tray = mount(label, service / (name+".blend"), counter)
    tray.scale = (size,)*3
    # The origin sits on the counter. Both the plate and the drink move
    # together along the grain, never tilting or passing through the wood.
    for frame, x, y in ((start,-2.61,.71),(start+6,-3.17,-.76)):
        tray.location = (x,y,.93)
        tray.keyframe_insert("location",frame=frame)
    for obj in tray.children:
        for frame,hidden in ((1,True),(start,False),(end+1,True)):
            obj.hide_render = obj.hide_viewport = hidden
            obj.keyframe_insert("hide_render",frame=frame)
            obj.keyframe_insert("hide_viewport",frame=frame)

for obj in scene.objects:
    if obj.type == "LIGHT":
        obj.location = actor.location + obj.location*2.03
        obj.data.energy *= 4.15
        obj.data.size *= 2.03
scene.camera.location = (0,-29,5.25)
scene.camera.rotation_euler = (pi/2,0,0)
scene.camera.data.ortho_scale = 10.5
scene.render.resolution_x, scene.render.resolution_y = 960,1008
scene.cycles.samples = 20
for frame,title in [(1,"Welcome"),(13,"What can I get you?"),(30,"For here"),(49,"To go")]:
    scene.timeline_markers.new(title,frame=frame)
scene.frame_set(6)
scene.render.filepath = "//Barista.png"
output.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
