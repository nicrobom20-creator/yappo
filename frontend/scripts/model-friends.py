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
from studio_rig import root, s
from character_finish import animate, arc, ball, blush, eyes, expression, mix, smooth

# Coat, markings, muzzle, iris, scarf and the lower iris reflection.
palette = {
    "bunny": ("fff1ea", "ecab86", "fffaf0", "662e59", "eb5475", "f49c84"),
    "bear": ("d47b40", "894531", "ffcf89", "442345", "168d94", "ffbe4a"),
    "fox": ("ff8429", "a4381a", "fff1cf", "356153", "127eaf", "89ffbf"),
    "cat": ("b5a2ff", "7b5ace", "f9edff", "353161", "8743b3", "7fede3"),
    "lumi": ("ffd251", "ce6f22", "fff9d6", "254481", "3544aa", "65e3fb"),
}
fur, shade, cream, iris, scarf, fleck = palette[kind]
bunny, bear, fox, cat, lumi = (kind == animal for animal in palette)
gold = "ffbf30"
if bunny:
    s.camera.data.ortho_scale = 5.27  # Reserve room for upright ears at the top of a jump.
body = root(kind, (0, 0, 0))
torso = root("Breath", (0, 0, 0), body)
head = root("Nod", (0, -.119, 2.435), torso)
arms, ears = [], []


def portrait(x, y, z):
    x = abs(x)
    color = mix(mix(fur,shade,.32),fur,smooth(-1.,.04,z))
    if y > -.06:
        return color
    # Follow the cheekbone into each ear, without a second protruding muzzle.
    if fox:
        curve = -.407+.38*x**2+.265*smooth(.71,.99,x)
        color = mix(color,cream,smooth(curve+.045,curve-.035,z))
        color = mix(color,"ffbf57",.88*smooth(1.24,.23,((x-.395)/.091)**2+((z-.342)/.046)**2))
    if cat:
        for i in range(2):
            f = ((x-.94)/.155)**2+((z+.14*i-.11-.17*(x-.903))/.046)**2
            color = mix(color,shade,smooth(1.45,.515,f))
        center = ((x-.193-.104*(z-.7))/.07)**2+((z-.806)/.205)**2
        middle = (x/.082)**2+((z-.826)/.285)**2
        color = mix(color,shade,smooth(1.18,.783,min(center,middle)))
    width = .42 if bear else .37
    muzzle = (x/width)**2 + ((z+.354)/(.335 if bear else .291))**2
    color = mix(color, cream, smooth(1.22,.84,muzzle))
    return blush(color,x,z,(.564,-.225),.149)


def belly(x,y,z):
    return mix(fur,cream,smooth(1.08,.946,(x/.704)**2 + ((z+.064)/.77)**2)) if y<0 else fur


ball("Body", (0, 0, 1.052), (.927 if bear else .816, .702, .863), fur, torso, taper=-.17, paint=belly)
ball("Head", (0, 0, .04), (1.354 if bear else 1.306, 1.031, 1.093), fur, head,
     taper=-.108, paint=portrait)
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
ball("Scarf", (0, -.01, 1.431), (.913, .812, .205), scarf, torso, -.067)
ball("Band", (0, -.016, 1.345), (.899, .774, .141), scarf, torso, .03)
ball("Knot", (.573, -.613, 1.172), (.172, .13, .315), scarf, torso, -.41)
ball("Pin", (.04, -.834, 1.248), (.16, .067, .163), gold, torso, sheen="glaze")
ball("Pin enamel", (.04, -.883, 1.248), (.119, .038, .123), "fff3cf", torso)
ball("Gem", (.04, -.913, 1.248), (.073, .021, .073), scarf, torso)

for side in (-1, 1):
    foot = root("Ankle", (side * .473, -.132, .287), body)
    foot.rotation_euler.z = side * .14
    ball("Foot", (0, -.062, 0), (.39, .512, .271), fur, foot)
    for k in (-1, 0, 1):
        ball("Toe", (.151*k, -.481+.045*abs(k), -.042), (.14, .153, .132), cream if not bear else "dfa06b", foot)
    arm = root("Shoulder", (.78*side, -.02, 1.288), torso)
    arms.append(arm)
    ball("Arm", (0, 0, -.315), (.256, .292, .491), fur, arm, taper=-.075)
    paw = root("Wrist", (0, -.053, -.665), arm)
    ball("Paw", (0, 0, 0), (.284, .259, .294), shade if fox else fur, paw)
    ball("Pad", (0, -.239, .018), (.126, .035, .102), "ff9b97" if not bear else "74312d", paw)
    for k in (-1, 0, 1):
        ball("Pad", (.131*k, -.201, -.136 + abs(k)*.04), (.057, .045, .059), "ffb39e", paw)
    if bunny:
        ear = root("Ear tilt", (side*.494, .075, .752), head)
        ball("Ear", (0, 0, .462), (.327, .242, .703), fur, ear)
        ball("Inner ear", (0, -.16, .482), (.195, .118, .533), "ff9799", ear)
    elif bear:
        ear = root("Ear tilt", (side*.948, .06, .774), head)
        ball("Ear", (0, 0, 0), (.424, .266, .43), fur, ear)
        ball("Inner ear", (0, -.18, .018), (.256, .146, .268), "7f3b26", ear)
        ball("Ear blush", (0, -.255, -.033), (.207, .093, .179), "fd9e7a", ear)
    else:
        ear = root("Ear tilt", (side*.821, .031, .69), head)
        length = .667 if fox else .55
        ball("Ear", (0, 0, .189), (.456, .308, length), fur, ear, taper=-.515)
        ball("Inner ear", (0, -.178, .194), (.284, .166, length * .723), "f47d82" if not lumi else "eb8b38", ear, taper=-.515)
        if fox:
            ball("Tip", (0, .002, .752), (.152, .125, .154), shade, ear, taper=-.54)
    ears.append(ear)
    if fox:
        for k in (0,1):
            ball("Fluff", ((1.02+.079*k)*side,-.326,-.51+.179*k), (.158,.224,.37), cream,
                 head, 1.05*side,-.562)
    if cat or lumi:
        for j in (-1,1):
            arc("Whisker", [(.916*side,-.775,-.342+j*.039), (1.132*side,-.69,-.369+j*.068),
                            (1.303*side,-.603,-.365+j*.114)], .014, shade, head)

if lumi:
    for length, angle in [(.206, 0), (.161, pi/2)]:
        ball("North star", (0, -.809, .68), (.056,.101,length), "fffef3", head, angle, sheen="glow")
elif not cat:
    for k in (-1, 0, 1):
        ball("Tuft", (k*.143, -.258, 1.064), (.143, .126, .225-.046*abs(k)), fur, head, -.402+k*.439, -.33)

gaze = eyes(head, .512, -.96, .049, mix(iris, fleck, .157),
            size=1.01 if bear else 1.065, tilt=.309, brows=shade if bear else None)
jaw = root("Smile", (0, -1.023, -.324), head)
ball("Mouth", (0, 0, -.058), (.165, .047, .152), "542039", jaw, sheen="glow",
     sculpt=lambda x,y,z: (x,y,z*(.41 if z>0 else 1.) + .25*x*x))
ball("Tongue", (0, -.044, -.137), (.096, .018, .046), "ff8181", jaw, sheen="glow")
ball("Nose", (0, -1.038, -.164), (.167 if bear else .107, .073, .099 if bear else .074),
     "52223a" if not bunny else "e76976", head, taper=.354, sheen="glaze")
# Two small curved lip corners remain visible even between syllables.
arc("Smile", [(0, -1.051, -.194), (0, -1.063, -.265)], .021, "542441", head, sheen="glow")
for side in (-1, 1):
    arc("Smile", [(0, -1.063, -.265), (.106*side, -1.062, -.337), (.213*side, -1.023, -.28)],
        .025, "542441", head, sheen="glow")


def pose(name, t):
    a = 2*pi*t
    chat, listen, jump, wave = (name == state for state in ("speak", "listen", "joy", "wave"))
    leap = max(0, sin(a))**2 if jump else 0
    body.location.z = (.133 if bunny else .239)*leap
    body.rotation_euler.z = (.132 if listen else -.121) + (.037 if wave else .02)*sin(a)
    torso.scale.z = 1+.014*sin(a)
    head.rotation_euler.y = (-.151 if listen else .044) + .048*cos(a)
    head.rotation_euler.x = -.025+.032*sin(a*(2 if chat else 1))-.043*leap
    tail.rotation_euler.y = .175*sin(a)
    jaw.scale.z = .63+.388*sin(3*a) if chat else 1.03 if jump else .67 if wave else .12
    expression(gaze,name,t)
    for i, side in enumerate((-1, 1)):
        up = jump or (i and (wave or chat))
        angle = 1.97+.333*sin(2*a) if jump or wave else 1.33+.198*sin(a)
        arms[i].rotation_euler.y = -side*(angle if up else .261+.081*sin(a))
        arms[i].rotation_euler.x = -.381 if up else -.541
        ears[i].rotation_euler.y = side*((.256 if bunny else .412)+.09*sin(a+i*1.16))
    for ob in [head, jaw, body, torso, tail] + arms + ears:
        for path in ("location","scale","rotation_euler"):
            ob.keyframe_insert(data_path=path)


animate(pose, destination)
