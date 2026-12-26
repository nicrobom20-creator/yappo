"""Render 25 real camera angles per map prop with Blender 4.3 and FFmpeg.

Generate the editable scenes with model-map-items.py first. From the repo root:
blender -b -t 2 --python-exit-code 1 -P frontend/scripts/render-map-views.py -- \
    /path/to/models frontend/public/journey [book cards puzzle mic headphones backpack]

One transparent 5x5 sheet per object, ordered left to right then top to bottom.
Camera azimuth goes from -24 to +24 degrees in 2 degree steps. Index 12 is
the camera from the original miniature. No lighting or geometry is replaced.
"""
import subprocess
import sys
from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ITEMS = ("book", "cards", "puzzle", "mic", "headphones", "backpack")
ANGLES = range(-24, 25, 2)
SIZE = 192


def geometry(scene):
    """Include the evaluated curves and rolled bevels in the framing pass."""
    graph = bpy.context.evaluated_depsgraph_get()
    clouds = []
    for obj in scene.objects:
        if obj.hide_render or obj.type not in {"MESH", "CURVE"}:
            continue
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        vertices = np.empty((len(mesh.vertices), 3), dtype=np.float32)
        mesh.vertices.foreach_get("co", vertices.ravel())
        matrix = np.asarray(evaluated.matrix_world)
        clouds.append(np.einsum("ij,kj->ki", matrix[:3, :3], vertices) + matrix[:3, 3])
        evaluated.to_mesh_clear()
    return np.concatenate(clouds)


def orbit(scene):
    camera = scene.camera
    if camera.data.type != "ORTHO":
        raise ValueError("Expected the orthographic map camera")
    points = geometry(scene)
    original = camera.matrix_world.to_quaternion()
    distance = (original.inverted() @ camera.location).z
    poses, span = [], 0
    for angle in ANGLES:
        rotation = Quaternion((0, 0, 1), radians(angle)) @ original
        axes = np.asarray(rotation.inverted().to_matrix())[:2]
        projected = np.einsum("ij,kj->ki", axes, points)
        low, high = projected.min(axis=0), projected.max(axis=0)
        cx, cy = (low+high)*.5
        poses.append((rotation, rotation @ Vector((cx, cy, distance))))
        span = max(span, *(high-low))
    # One zoom for the entire sweep. Centre each silhouette between the same
    # guides and allow at least 4% of the tile on each side for antialiasing.
    camera.data.ortho_scale = max(camera.data.ortho_scale, span/.92)
    camera.rotation_mode = "QUATERNION"
    return poses


def render(model, output):
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.use_persistent_data = True
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.compression = 15
    scene.cycles.samples = 64
    scene.cycles.adaptive_min_samples = 24
    scene.cycles.adaptive_threshold = .042
    scene.cycles.filter_width = 1.7
    scene.cycles.use_animated_seed = False
    with TemporaryDirectory(prefix="yappo-views-") as work:
        folder = Path(work)
        for i, (rotation, position) in enumerate(orbit(scene)):
            scene.camera.rotation_quaternion = rotation
            scene.camera.location = position
            scene.render.filepath = str(folder / f"{i:02d}.png")
            bpy.ops.render.render(write_still=True)
        atlas = folder / "angles.webp"
        subprocess.run([
            "ffmpeg", "-v", "error", "-threads", "1", "-i", str(folder / "%02d.png"),
            "-filter_threads", "1", "-vf", "format=rgba,tile=5x5", "-frames:v", "1",
            "-c:v", "libwebp", "-quality", "86", "-compression_level", "6", str(atlas),
        ], check=True)
        output.write_bytes(atlas.read_bytes())
        print(f"Rendered {output.name} ({output.stat().st_size} bytes)", flush=True)


if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError(__doc__)
source, target, *selection = sys.argv[sys.argv.index("--") + 1:]
models, images = Path(source).resolve(), Path(target).resolve()
if set(selection) - set(ITEMS):
    raise ValueError(f"Unknown items. Choose from {ITEMS}")
images.mkdir(parents=True, exist_ok=True)
for name in selection or ITEMS:
    render(models / f"map-{name}.blend", images / f"views-{name}.webp")
