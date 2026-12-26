"""The four growth stages, from Yappo's original Blender 4.3 character rig.

Run once for each phase, e.g. from the repository root:
for phase in egg chick teen captain; do
  blender -b -t 2 --python-exit-code 1 -P frontend/scripts/model-pet.py -- \
      "$phase" /path/to/models frontend/public/journey
done

Optional last argument 'proof' renders three small previews instead of the
release files. Export needs FFmpeg with libwebp. Joy sheets run left-to-right,
25 frames, 20 fps, neutral ends.
"""
import runpy
import subprocess
import sys
from math import cos, pi, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError(__doc__)
phase, source, target, *flags = sys.argv[sys.argv.index("--")+1:]
if phase not in {"egg", "chick", "teen", "captain"} or flags not in ([], ["proof"]):
    raise ValueError(__doc__)
models, images = Path(source).resolve(), Path(target).resolve()
for folder in (models, images):
    folder.mkdir(parents=True, exist_ok=True)
stem = "pet-" + phase

# The source script builds the full rig, including painted face, wings, beak
# and hiding the inactive eyelids inside the head. Replace only its timeline.
with TemporaryDirectory(prefix="yappo-rig-") as work:
    old_argv = sys.argv
    try:
        sys.argv = ["blender", "--", str(Path(work) / "base.blend")]
        rig = runpy.run_path(str(Path(__file__).with_name("model-yappo.py")))
    finally:
        sys.argv = old_argv
from studio_rig import aim, root, s
from character_finish import arc, ball, coat, expression

s.frame_set(25)
for obj in s.objects:
    if obj.animation_data:
        obj.animation_data_clear()
body, chest, head, tuft, jaw, wings, gaze = (
    rig[key] for key in ("body", "chest", "head", "tuft", "jaw", "wings", "gaze"))
s.render.threads_mode = "FIXED"
s.render.threads = 2
s.render.film_transparent = True
s.render.use_persistent_data = True
# The original painted shader uses only emission and ambient occlusion.
# Avoid rebuilding a light tree for every triangle on each frame.
s.cycles.use_light_tree = False
s.render.fps = 20
s.frame_start, s.frame_end = 1, 25
s.render.resolution_percentage = 100
bpy.context.preferences.filepaths.save_version = 0
gold, yellow, coral = "ffb42c", "ffdf71", "ff614b"
cream, jade, blue, navy = "fff4ce", "23d7ab", "3158bd", "1a2e64"


def hide(*ancestors):
    for obj in list(s.objects):
        part = obj
        while part:
            if part.name.split(".")[0] in ancestors:
                obj.hide_render = obj.hide_viewport = True
                break
            part = part.parent


def shell(parent, name, radius, height, upper=False):
    """Turned porcelain with a gently scalloped break and an ivory inner wall."""
    steps = 112
    points, faces = [], []
    for row in range(19):
        u = row/18
        for i in range(steps):
            a = tau*i/steps
            lip = .135*(1-2*abs(((8*i/steps+.5) % 1)*2-1))
            r = radius*cos(u*pi/2)*(1-.095*u)
            z = height*sin(u*pi/2) + lip*(1-u)**4
            points.append((r*sin(a), -r*cos(a), z if upper else -z))
            if row:
                p, q = row*steps+i, row*steps+(i+1)%steps
                face = (p-steps, q-steps, q, p)
                faces.append(face if upper else face[::-1])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    piece = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(piece)
    piece.parent = parent
    for poly in mesh.polygons:
        poly.use_smooth = True
    coat(piece, cream, "glaze")
    edge = piece.modifiers.new("Porcelain wall", "SOLIDIFY")
    edge.thickness = .068
    bevel = piece.modifiers.new("Soft break", "BEVEL")
    bevel.width, bevel.segments = .024, 3
    piece.modifiers.new("Soft shell", "SUBSURF").render_levels = 1
    # Hand-painted enamel spots follow the same curved surface as the shell.
    for row, u in enumerate((.20,.394)):
        r = radius*cos(u*pi/2)*(1-.095*u)
        z = height*sin(u*pi/2)* (1 if upper else -1)
        for i in range(12):
            a = (i+.5*row)*tau/12
            tone = (jade, coral, gold, "65adf6")[(i+2*row)%4]
            size = .123 if row == 0 else .085
            spot = ball("Polka dot", (r*sin(a),-r*cos(a),z), (size,.029,size*1.14),
                        tone, parent, sheen="glaze")
            spot.rotation_euler = (-u*1.42 if upper else u*1.42, 0, a)


def nest():
    woven = root("Woven nest", (0,0,0))
    ball("Bed", (0,0,.323), (1.42,1.18,.311), "ac5824", woven)
    for row, tone in enumerate(("cf702b","ed9635","ffbf57")):
        for strand in range(2):
            points = []
            for i in range(49):
                # Put the two rounded ends of the reed behind the egg.
                a = pi + tau*i/48
                weave = 8*a + pi*strand + row*.68
                r = 1.20 + row*.16 + .061*cos(weave)
                points.append((r*sin(a), -.865*r*cos(a), .256+.154*row+.075*sin(weave)))
            arc("Willow", points, .101, tone, woven)
    for side in (-1,1):
        for j in range(3):
            leaf = ball("Leaf", (side*(1.343+.163*j),-.31+.18*j,.603+.088*(2-j)),
                        (.181,.093,.37), ("0aab6f","85d92b","22d890")[j], woven,
                        side*(.41+.468*j), taper=-.28)
            leaf.rotation_euler.x = -.35


def uniform():
    hide("Body", "Bib feather", "Headband", "Headband piping", "Crest")
    hat = root("Captain's hat", (.014,-.006,.953), head)
    hat.rotation_euler = (.062,-.143,.025)
    ball("Cap crown", (0,.021,.285), (1.139,.95,.511), "fffaf0", hat, taper=.18)
    ball("Band", (0,-.045,.013), (1.053,.906,.254), navy, hat, sheen="glaze")
    ball("Visor trim", (0,-.624,-.07), (.986,.66,.111), gold, hat, sheen="glaze")
    ball("Peak", (0,-.646,-.109), (.985,.662,.118), "142850", hat, sheen="glaze")
    arc("Gold cord", [(-.98,-.366,.102),(-.67,-.781,.099),(0,-.946,.042),
                      (.67,-.781,.099),(.98,-.366,.102)], .041,gold,hat,sheen="glaze")
    for side in (-1,1):
        ball("Button", (.953*side,-.41,.092),(.097,.084,.085),yellow,hat,sheen="glaze")
    ball("Emblem border", (0,-.933,.314), (.363,.105,.369), gold,hat,sheen="glaze")
    ball("Navy enamel", (0,-1.006,.314), (.315,.069,.317), navy,hat,sheen="glaze")
    arc("Anchor",[(0,-1.087,.461),(0,-1.087,.13)],.037,yellow,hat,sheen="glaze")
    arc("Stock",[(-.119,-1.087,.361),(.119,-1.087,.361)],.033,yellow,hat,sheen="glaze")
    arc("Flukes",[(-.201,-1.084,.294),(-.144,-1.089,.187),(0,-1.088,.13),
                  (.144,-1.089,.187),(.201,-1.084,.294)],.037,yellow,hat,sheen="glaze")
    ball("Ring",(0,-1.091,.487),(.066,.031,.067),yellow,hat,sheen="glaze")
    ball("Navy coat",(0,.05,1.041),(.967,.819,.865),blue,chest,taper=-.14)
    for side in (-1,1):
        arc("Collar",[(0,-.798,1.069),(.455*side,-.624,1.411),(.721*side,-.381,1.52)],
            .099,"fffaf4",chest)
        for z,y in ((.733,-.782),(1.019,-.816)):
            ball("Brass button",(.317*side,y+.055,z),(.076,.052,.076),yellow,chest,sheen="glaze")
        ball("Scarf tail",(.093*side,-.849,.934),(.091,.059,.213),coral,chest,-.434*side)
    ball("Scarf knot",(0,-.878,1.111),(.136,.102,.136),"ef4245",chest)
    return hat


if phase in {"egg", "chick"}:
    hide("Body", "Step", "Earpiece", "Bib feather", "Headband", "Headband piping")
    if phase == "egg":
        hide("Wing")
        nest()
        lower = root("Shell", (0,0,1.759), body)
        cap = root("Lifting cap", (0,0,2.52), body)
        shell(lower,"Egg base",1.388,1.472)
        shell(cap,"Egg lid",1.333,1.311,True)
        head.location, head.scale = (0,-.058,2.142), (.896,)*3
        tuft.parent = cap
        tuft.location, tuft.scale = (.024,-.191,1.244), (.69,)*3
    else:
        lower = root("Shell", (0,0,1.372))
        shell(lower,"Cradle",1.387,1.327)
        head.location = (0,-.163,2.342)
        head.scale = (1.036,)*3
        tuft.scale = (.817,)*3
        for side, wing in zip((-1,1), wings):
            wing.location = (.872*side,-.892,1.442)
            wing.scale = (.668,)*3
elif phase == "captain":
    cap = uniform()


def pulse(t, start, end):
    if t <= start or t >= end:
        return 0
    return sin(pi*(t-start)/(end-start))**2


def pose(t):
    windup, leap, land = pulse(t,0,.24), pulse(t,.18,.72), pulse(t,.66,.88)
    lift, settle = pulse(t,.11,.80), pulse(t,.68,1)
    bob = leap-.33*windup+.1*settle
    body.rotation_euler.z = .088 + .102*lift - .093*settle
    body.location.z = .207*leap if phase != "egg" else .053*leap
    chest.scale.z = 1-.068*windup-.045*land+.016*settle
    head.rotation_euler = (-.026-.071*leap, -.058+.131*lift-.061*settle, 0)
    tuft.rotation_euler.y = -.091*cos(tau*t)-.164*leap
    jaw.scale.z = .628 + .452*lift
    expression(gaze,"joy" if .305 < t < .662 else "idle",0)
    for side, wing in zip((-1,1), wings):
        angle = .297 + 1.755*lift + .162*sin(6*pi*t)*lift
        wing.rotation_euler = (-.38,-side*angle,0)
        if phase == "chick":
            wing.rotation_euler.x = -1.087+.475*leap
            wing.rotation_euler.y *= .872
    parts = [body,chest,head,tuft,jaw,*wings]
    if phase == "egg":
        chest.scale.z = 1
        cap.location.z = 2.568+.29*bob
        cap.rotation_euler.y = .042+.125*lift-.07*settle
        head.location.z = 2.127+.123*bob
        body.rotation_euler.y = .058*windup-.065*lift+.04*settle
        parts.append(cap)
    elif phase == "captain":
        cap.rotation_euler.y = -.143-.089*pulse(t,.235,.815)
        parts.append(cap)
    for part in parts:
        for channel in ("location","rotation_euler","scale"):
            part.keyframe_insert(data_path=channel)


s.camera.location = (0,-13,3.271)
aim(s.camera, (0,0,2.13 if phase != "egg" else 2.242))
s.camera.data.ortho_scale = {"egg":5.061,"chick":4.794,"teen":4.977,"captain":5.272}[phase]
for i in range(25):
    s.frame_set(i+1)
    pose(i/24)
s.frame_set(1)


def render(path, size, samples):
    s.render.resolution_x = s.render.resolution_y = size
    s.cycles.samples = samples
    s.render.image_settings.file_format = "WEBP" if path.suffix == ".webp" else "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.quality = 92
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


if flags:
    for frame in (1,12,25):
        s.frame_set(frame)
        render(images / f"{stem}-{frame}.png",224,3)
else:
    s.render.resolution_x = s.render.resolution_y = 448
    s.render.filepath = f"//{stem}-"
    s.cycles.samples = 12
    bpy.ops.wm.save_as_mainfile(filepath=str(models / f"{stem}.blend"), compress=True, relative_remap=False)
    with TemporaryDirectory(prefix="yappo-cheer-") as work:
        folder = Path(work)
        poster = folder / "poster.webp"
        render(poster, 448, 12)
        for i in range(25):
            s.frame_set(i+1)
            render(folder / f"{i:02d}.png",288,6)
        atlas = folder / "joy.webp"
        subprocess.run(["ffmpeg","-v","error","-threads","1","-i",str(folder / "%02d.png"),
                        "-filter_threads","1","-vf","format=rgba,tile=5x5","-frames:v","1",
                        "-c:v","libwebp","-quality","86","-compression_level","5",str(atlas)],check=True)
        # Publish only when the poster and the full atlas both rendered.
        (images / f"{stem}.webp").write_bytes(poster.read_bytes())
        (images / f"{stem}-joy.webp").write_bytes(atlas.read_bytes())
