"""Model and animate one of Yappo's friends. Run with Blender 4.3 in background mode."""
import sys
from math import cos, sin, pi
from pathlib import Path

import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run blender -b -P model-friends.py -- mascot /path/to/mascot.blend")
kind, output = sys.argv[sys.argv.index("--") + 1:]
destination = Path(output).resolve()
if destination.suffix != ".blend" or destination.exists():
    raise ValueError("Choose a new .blend file")

sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import animate, arc, ball, root, s

# Coat, darker guard hairs, muzzle, iris, knit scarf and iris fleck.
palette = {
    "bunny": ("fff1da", "ecab86", "fffaf0", "662e59", "eb5475", "f49c84"),
    "bear": ("bc6938", "683529", "ffcf89", "442345", "168d94", "ffbe4a"),
    "fox": ("ff781c", "a4381a", "fff1cf", "356153", "127eaf", "89ffbf"),
    "cat": ("a193fb", "6144bc", "f9edff", "353161", "8743b3", "7fede3"),
    "lumi": ("ffd251", "ce6f22", "fff9d6", "254481", "3544aa", "65e3fb"),
}
fur, shade, cream, iris, scarf, fleck = palette[kind]
bunny, bear, fox, cat, lumi = (kind == animal for animal in palette)
ink, gold = "141431", "ffbf30"
s.cycles.samples = 15
s.render.resolution_x = s.render.resolution_y = 320
if bunny:
    s.camera.data.ortho_scale = 5.12  # Reserve room for upright ears at the top of a jump.
body = root(kind, (0, 0, 0))
torso = root("Breath", (0, 0, 0), body)
head = root("Nod", (0, 0, 2.4), torso)
arms, eyes, ears = [], [], []
ball("Body", (0, 0, 1.13), (.9 if bear else .8, .68, .94), fur, torso, taper=-.17)
ball("Chest", (0, -.45, 1.03), (.64 if bear else .56, .31, .676), cream, torso)
ball("Head", (0, 0, .04), (1.32 if bear else 1.26, .98, 1.065), fur, head, taper=-.085)
tail = root("Swish", (-.53, .36, .63), torso)
if fox:
    ball("Tail", (-.62, .05, .39), (.433, .445, .825), fur, tail, -.88, .21)
    ball("Tip", (-1.104, .04, .76), (.356, .36, .48), cream, tail, -.77, -.4)
elif cat or lumi:
    arc("Tail", [(0, 0, 0), (-.8, .12, -.125), (-1.02, .08, .27), (-1.12, .02, .48)], .18, fur, tail)
    ball("Tip", (-1.15, .02, .51), (.211, .206, .25), cream, tail, -.5)
elif bunny:
    ball("Tail", (-.38, .08, .07), (.29, .278, .307), cream, tail)

# Cloth with a turned edge and a small enamel pin below the chin.
ball("Scarf", (0, -.01, 1.58), (.89, .807, .252), scarf, torso, -.067)
ball("Band", (0, -.016, 1.49), (.883, .78, .178), scarf, torso, .03)
ball("Knot", (.531, -.604, 1.37), (.147, .125, .287), scarf, torso, -.41)
ball("Pin", (.04, -.834, 1.389), (.16, .067, .163), gold, torso)
ball("Pin enamel", (.04, -.883, 1.389), (.119, .038, .123), "fff3cf", torso)
ball("Gem", (.04, -.913, 1.389), (.073, .021, .073), scarf, torso)

for side in (-1, 1):
    foot = root("Ankle", (side * .473, -.132, .287), body)
    foot.rotation_euler.z = side * .14
    ball("Foot", (0, -.062, 0), (.379, .534, .27), fur, foot)
    for k in (-1, 0, 1):
        ball("Toe", (.157*k, -.448, -.028), (.138, .164, .138), cream if not bear else "dfa06b", foot)
    arm = root("Shoulder", (.763*side, -.02, 1.374), torso)
    arms.append(arm)
    ball("Arm", (0, 0, -.315), (.247, .292, .491), fur, arm, taper=-.075)
    paw = root("Wrist", (0, -.053, -.665), arm)
    ball("Paw", (0, 0, 0), (.272, .253, .282), shade if fox else fur, paw)
    ball("Pad", (0, -.239, .018), (.126, .035, .102), "ff9b97" if not bear else "74312d", paw)
    for k in (-1, 0, 1):
        ball("Pad", (.121*k, -.179, -.149 + abs(k)*.04), (.057, .045, .059), "ffb39e", paw)
    if bunny:
        ear = root("Ear tilt", (side*.494, .075, .752), head)
        ball("Ear", (0, 0, .462), (.302, .236, .728), fur, ear)
        ball("Inner ear", (0, -.16, .482), (.181, .11, .562), "ff9799", ear)
    elif bear:
        ear = root("Ear tilt", (side*.948, .06, .774), head)
        ball("Ear", (0, 0, 0), (.424, .266, .43), fur, ear)
        ball("Inner ear", (0, -.18, .018), (.256, .146, .268), "7f3b26", ear)
        ball("Ear blush", (0, -.255, -.033), (.207, .093, .179), "fd9e7a", ear)
    else:
        ear = root("Ear tilt", (side*.821, .031, .69), head)
        length = .667 if fox else .55
        ball("Ear", (0, 0, .189), (.437, .302, length), fur, ear, taper=-.63)
        ball("Inner ear", (0, -.178, .194), (.284, .166, length * .723), "f47d82" if not lumi else "eb8b38", ear, taper=-.63)
        if fox:
            ball("Tip", (0, .002, .752), (.132, .112, .155), shade, ear, taper=-.54)
    ears.append(ear)
    if fox:
        for i in range(2):
            ball("Fluff", ((.94 + i*.12)*side, -.368, -.498+i*.208),
                 (.239, .292, .419), cream, head, 1.05*side, -.57)
        ball("Muzzle", (.613*side, -.637, -.46), (.56, .305, .344), cream, head, side*1.1, .14)
    if cat:
        for k in (0, 1):
            ball("Tabby", (1.141*side, -.388, .117 - .167*k), (.153, .122, .06), shade, head, -side*.24)
    ball("Cheek", (side*.837, -.81, -.288), (.171, .076, .109), "ff8685", head, -.22*side)
    for k in (-1, 1):
        ball("Blush", (side*.841 + k*.034, -.89, -.281), (.014, .014, .044), "ffc4b3", head, .32)
    eye = root("Blink", (side*.483, -.914, .052), head)
    eyes.append(eye)
    ball("Sclera", (0, .023, .009), (.271, .116, .321), "fff6da", eye)
    ball("Iris", (-side*.019, -.033, .02), (.25, .138, .296), iris, eye)
    ball("Pupil", (-side*.019, -.076, .047), (.207, .118, .249), ink, eye)
    ball("Catchlight", (-.075, -.186, .155), (.071, .036, .075), "fffef3", eye)
    ball("Catchlight", (.086, -.178, -.02), (.036, .027, .037), "fffef3", eye)
    ball("Iris gleam", (-.008, -.132, -.161), (.073, .041, .03), fleck, eye)
    arc("Brow", [(.411 * side, -.866, .474), (.533 * side, -.755, .534), (.677 * side, -.674, .51)],
        .04, shade, head)

if cat:
    for k in (-1, 0, 1):
        ball("Tabby", (k*.212, -.625, .802), (.087, .108, .213 - .043*abs(k)), shade, head, k*.245)
elif lumi:
    for length, angle in [(.25, 0), (.19, pi/2)]:
        ball("North star", (0, -.75, .717), (.082, .095, length), "fffef3", head, angle)
else:
    for k in (-1, 0, 1):
        ball("Tuft", (k*.125, -.252, 1.038), (.131, .117, .201-.034*abs(k)), fur, head, -.39+k*.439, -.35)

ball("Muzzle", (0, -.881, -.369), (.502 if bear else .453, .206, .335), cream, head)
jaw = root("Smile", (0, -1.087, -.414), head)
ball("Mouth", (0, 0, -.051), (.132, .036, .126), "5b213c", jaw)
ball("Tongue", (0, -.03, -.099), (.083, .023, .053), "ff7587", jaw)
ball("Nose", (0, -1.098, -.211), (.166 if bear else .116, .076, .094 if bear else .077),
     "513144" if not bunny else "e76976", head, taper=.354)
ball("Nose glint", (-.03, -1.169, -.17), (.03, .014, .014), "fff1db", head)
arc("Smile", [(0, -1.092, -.228), (0, -1.12, -.334)], .026, "542441", head)
for side in (-1, 1):
    arc("Smile", [(0, -1.12, -.329), (.101*side, -1.119, -.4), (.236*side, -1.058, -.335)],
        .027, "542441", head)
    if cat or lumi:
        for j in (-1, 1):
            arc("Whisker", [(.7*side, -.84, -.465), (1.124*side, -.71, -.458+j*.074)],
                .015, shade, head)


def pose(name, t):
    a = 2*pi*t
    chat, listen, jump, wave = (name == state for state in ("speak", "listen", "joy", "wave"))
    body.location.z = (.133 if bunny else .239)*max(0, sin(a))**2 if jump else 0
    body.rotation_euler.z = (.132 if listen else -.121) + (.037 if wave else .02)*sin(a)
    torso.scale.z = 1 + .014*sin(a)
    head.rotation_euler.y = (-.151 if listen else .044) + .048*cos(a)
    head.rotation_euler.x = .064+.032*sin(a*(2 if chat else 1))
    tail.rotation_euler.y = .186*sin(a)
    jaw.scale.z = .29 + (.73*(.54+.46*sin(3*a)) if chat else .64 if jump or wave else .07)
    for i, side in enumerate((-1, 1)):
        eyes[i].scale.z = .074 if abs(t-.75)<.02 else 1
        up = jump or (i and (wave or chat))
        arms[i].rotation_euler.y = -side*((1.98+.347*sin(2*a)) if up else (.255+.106*sin(a)))
        arms[i].rotation_euler.x = -.216 if up else -.397
        ears[i].rotation_euler.y = side*((.256 if bunny else .412)+.09*sin(a+i*1.16))
    for ob in [head, jaw, body, torso, tail] + eyes + arms + ears:
        for path in ("location", "scale", "rotation_euler"):
            ob.keyframe_insert(data_path=path)


animate(pose, destination)
