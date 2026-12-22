"""Render nine articulated passes from the same orthographic Blender scene.

Each pass uses an identical canvas. Keep pivot coordinates in that canvas so the
browser can turn the head, jaw and shoulders without resampling the entire cast.
"""
import json
import sys
from math import atan2, degrees
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

name, directory = sys.argv[sys.argv.index("--") + 1:]
out = Path(directory).resolve()
out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
objects = bpy.data.objects
bird = name == "yappo"
s.frame_set(25)
s.render.resolution_x = s.render.resolution_y = 640
s.cycles.samples = 10
for obj in s.objects:
    if obj.animation_data:
        obj.animation_data_clear()
head, chest = objects["Nod"], objects["Breath"]
arm = "Wing" if bird else "Shoulder"
jaw = objects["Jaw" if bird else "Smile"]
left, right = sorted((o for o in s.objects if o.type == "EMPTY" and o.name.split(".")[0] == arm),
                     key=lambda o: o.location.x)
assert left.location.x < 0 < right.location.x
# Face the task on the right, with a neutral base for all gesture transitions.
chest.parent.rotation_euler.z = .12
head.rotation_euler.y = -.046
head.rotation_euler.x = -.029
jaw.scale.z = 1.03
for sign, shoulder in ((1, left), (-1, right)):
    shoulder.rotation_euler.y = sign * .29
    shoulder.rotation_euler.x = -.36
for side in ("", ".001"):
    objects["Happy lids" + side].location.y = -.045

bpy.context.view_layer.update()


def project(ob, p=(0, 0, 0)):
    v = world_to_camera_view(s, s.camera, ob.matrix_world @ Vector(p))
    return [round(100*v.x, 3), round(100*(1-v.y), 3)]


eye = (-1.015, .006) if bird else (-1.005, .049)
x, y = project(head, (0, *eye))
u, v = project(head, (1, *eye))
sockets = dict(left=project(left), right=project(right), head=project(head), mouth=project(jaw),
               eyes=[x, y, round(degrees(atan2(v-y, u-x)), 3)],
               chest=project(chest, (0, -.81, 1.395 if bird else 1.348)))
(out / "joints.json").write_text(json.dumps(sockets))


def piece(ob):
    if ob.name in ("Upper bill", "Sunkiss", "Nose") or ob.name.startswith("Smile."):
        return 8
    while ob:
        if ob == right:
            return 3
        if ob == left:
            return 2
        if ob == jaw:
            return 7
        if ob.name.startswith("Open eyes"):
            return 5
        if ob.name.startswith("Happy lids"):
            return 6
        if ob == head:
            return 4
        if ob == chest:
            return 1
        ob = ob.parent
    return 0


groups = [(ob, piece(ob)) for ob in s.objects if ob.type in {"MESH", "CURVE"}]
for i in range(9):
    assert any(index == i for _, index in groups), (name, i)
    for ob, index in groups:
        ob.hide_render = index != i
    s.render.filepath = str(out / f"part-{i}.png")
    bpy.ops.render.render(write_still=True)
