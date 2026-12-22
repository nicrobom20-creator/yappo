"""Model and animate Yappo in Blender 4.3. See docs/STUDIO_AUDIO.md."""
import sys
from math import cos, pi, sin, sqrt
from pathlib import Path
import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode with an output path after --")
output, = sys.argv[sys.argv.index("--") + 1:]
destination = Path(output).resolve()
if destination.suffix != ".blend" or destination.exists():
    raise ValueError("Choose a new .blend file")

sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import root
from character_finish import animate, arc, ball, blush, eyes, expression, mix, smooth

green, lime, leaf = "84e434", "dfef60", "4bc939"
blue, coral, gold = "3463ec", "ff544c", "ffb42c"
body = root("Yappo", (0, 0, 0))
chest = root("Breath", (0, 0, 0), body)
head = root("Nod", (0, -.164, 2.517), chest)
tuft = root("Crest", (0, -.2, 1.025), head)


def plumage(x, y, z):
    x = abs(x)
    plum = mix("23ac55","93ef23", smooth(-.82, .79, z))
    if y > -.1:
        return plum
    # Twin lobes meet in a soft heart. Paint on the mesh so there are no eye sockets.
    d = ((x-.314)/.484)**2 + ((z+.175)/.673)**2
    if z<-.18:
        d = min(d, (x/.644)**2 + ((z+.185)/.68)**2)
    mask = mix("ffea9f","f2ffab", smooth(-.64,.3,z))
    face = mix(plum, mask, smooth(1.074,.947,d))
    return blush(face, x, z, (.553,-.251), .137)


def bib(x,y,z):
    coat = mix("34c347",green,smooth(-1,.7,z))
    d = (x/.718)**2+((z+.128)/.737)**2
    return mix(coat, mix("ffdf67","fbffa4", smooth(-1.,.28,z)), smooth(1.026,.965,d)) if y < 0 else coat


ball("Body", (0, .051, 1.046), (.944,.802,.854), green, chest, taper=-.143, paint=bib)
ball("Head", (0, 0, 0), (1.36,1.045,1.13), green, head, taper=-.069, paint=plumage)
arc("Headband", [(1.394*cos(a*pi/12), .012, 1.205*sin(a*pi/12)-.03) for a in range(13)],
    .101, blue, head, sheen="glaze")
arc("Headband piping", [(1.394*cos(a*pi/12), -.081, 1.218*sin(a*pi/12)-.032) for a in range(13)],
    .017, "9bdcff", head)
for x, y, height, lean, tone in [(-.177,.029,.358,-.45,"ff9b27"),(.144,.043,.382,.84,"ff5342"),
                                  (-.028,-.138,.473,.336,"ff7141")]:
    ball("Swept crest", (x,y,.158), (.176,.155,height), tone, tuft, lean, -.097,
         sculpt=lambda x,y,z: (x+.63*z*z,y+.5*z*z,z))
wings = []
for side in (-1,1):
    foot = root("Step", (.444*side,-.165,.201), body)
    foot.rotation_euler.z = side*.16
    ball("Foot", (0,0,.011), (.329,.396,.184), "ff9221", foot)
    for k in (-1,0,1):
        toe = ball("Toe", (k*.189,-.24+.041*abs(k),-.019), (.16,.285-.044*abs(k),.157),
                   "ffac27", foot)
        toe.rotation_euler.z = k*.21
    cup = root("Earpiece", (side*1.314,0,-.076), head)
    cup.rotation_euler.z = -side*.27
    cup.rotation_euler.y = -side*.12
    ball("Cushion", (0,0,0), (.19,.499,.493), "243162", cup)
    ball("Piping", (.105*side,0,0), (.15,.472,.468), gold, cup, sheen="glaze")
    ball("Earphone", (.197*side,0,0), (.223,.462,.454), coral, cup, sheen="glaze")
    ball("Medallion", (.363*side,0,0), (.082,.29,.286), "b42e4e", cup)
    ball("Enamel", (.393*side,0,0), (.069,.245,.242), "ff8762", cup, sheen="glaze")
    for d in (-1,1):
        ball("Music bar", (.466*side,d*.063,0), (.015,.021,.084 if d==1 else .044), "fff3b7", cup)
    ball("Music bar", (.466*side,0,0), (.015,.024,.122), "fff3b7", cup)
    wing = root("Wing", (.8*side,-.006,1.271), chest)
    wings.append(wing)
    ball("Wing", (0,0,-.321), (.345,.388,.533), leaf, wing, taper=.18)
    for j in range(3):
        ball("Primaries", (side*(-.162+j*.158),-.154,-.567+j*.057),
             (.162,.175,.369-.028*j), ("06a478","12ac5c","42cc42")[j], wing,
             side*(.15-j*.139), .164)
    ball("Coverts", (0,-.231,-.366), (.326,.181,.362), "63d92f", wing, taper=.11)
    for x, z in [(-.099,-.412),(.073,-.33)]:
        ball("Feather flash", (x*side,-.397,z), (.046,.011,.078), "b1ed54", wing, -.24*side)
# Soft, stamped plumage on the bib.
for dx, dz in ((-.149,1.05),(.149,1.05),(0,.896)):
    for sign in (-1,1):
        ball("Bib feather", (dx+sign*.034,-.749+abs(dx)*.073,dz), (.038,.022,.071),
             "ffc13b", chest, .715*sign, sheen="glow")

gaze = eyes(head, .511, -.969, .006, size=1.085, tilt=.29, brows="58a02a")
# The top bill curls up into two corners, with an articulated lower lip behind it.
def bill(x,y,z):
    return x, y+.22*x*x, z*(1 if z>0 else .45)+.41*x*x


def smile(x,y,z):
    return x, y+.32*x*x, z*(.45 if z>0 else 1.)+.46*x*x


jaw = root("Jaw", (0,-1.099,-.282), head)
ball("Lower bill", (0,-.025,-.044), (.25,.152,.214), "ff841b", jaw, sculpt=smile)
ball("Smile", (0,-.147,.01), (.227,.067,.196), "642034", jaw, sculpt=smile)
ball("Tongue", (0,-.198,-.11), (.133,.02,.063), "ff7679", jaw)
ball("Upper bill", (0,-1.137,-.244), (.295,.23,.184), "ffac14", head, sculpt=bill, sheen="glaze")
ball("Sunkiss", (-.098,-1.319,-.149), (.053,.012,.02), "ffefa4", head, -.291)


def pose(name, t):
    a = 2*pi*t
    chat, listen, jump, wave = (name == state for state in ("speak","listen","joy","wave"))
    leap = max(0,sin(a))**2 if jump else 0
    body.location.z = .187*leap
    body.rotation_euler.z = (.14 if listen else -.121) + .043*sin(a)
    chest.scale.z = 1+.017*sin(a) - (.029 if jump and t>.5 else 0)
    head.rotation_euler.y = (-.167 if listen else .058)+.055*cos(a)
    head.rotation_euler.x = -.014+.036*sin(a*(2 if chat else 1))-.079*leap
    tuft.rotation_euler.y = -.1*cos(a-.73)-.15*leap
    expression(gaze,name,t)
    for i,side in enumerate((-1,1)):
        up = jump or ((wave or chat) and i==1)
        sweep = 2.027 + .28*sin(2*a) if wave or jump else 1.42+.255*sin(a)
        wings[i].rotation_euler.y = -side*(sweep if up else .286+.073*sin(a))
        wings[i].rotation_euler.x = -.349 if up else -.61
    jaw.scale.z = (.72+.379*sin(3*a)) if chat else 1.03 if jump else .83 if wave else .525+.074*sin(a)
    for ob in [jaw, head, body, chest, tuft] + wings:
        for path in ("location","scale","rotation_euler"):
            ob.keyframe_insert(data_path=path)


animate(pose, destination)
