"""One Blender render per wearable, in the same 256px coordinates as the head and collar."""
from math import cos, sin, pi
from pathlib import Path
import sys
import json
import bpy as b

if not b.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode with an output directory after --")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, arc, ball, mat, root, s

s.camera.location = (0, -13, 1.06)
aim(s.camera, (0, 0, 0))
s.camera.data.ortho_scale = 5.12
s.render.resolution_x = s.render.resolution_y = 320
s.cycles.samples = 22
gold, brass, night, ice = "ffbf30", "e5761c", "15205b", "fffef3"
red, sky, mint = "ed3158", "278dee", "15d997"
parts = {}


def piece(key):
    global parent
    parent = parts[key] = root(key, (0, 0, 0))


def orb(x,z,w,h,color,angle=0,depth=None,y=0,knit=False,base=None):
    ob = ball("Scarf" if knit else "Glass", (x/50,y/50,z/50), (w/50,(depth or w*.58)/50,h/50),
                color, parent, angle)
    if base is not None:
        for v in ob.data.vertices:
            v.co.z = max(v.co.z, (base-z)/h)
    return ob


def stitch(pts, size, color, y=-24):
    arc("Thread", [(x/50, y/50, z/50) for x,z in pts],size/50,color,parent)


def band(x,z,w,d,h,color,y=0,r=4,roll=0,knit=False):
    b.ops.mesh.primitive_cube_add(size=1)
    ob=b.context.object
    ob.dimensions = (w/50,d/50,h/50)
    b.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.parent=parent
    ob.location=(x/50,y/50,z/50)
    ob.rotation_euler.y=roll
    bevel=ob.modifiers.new("Edge","BEVEL")
    bevel.width,bevel.segments=r/50,6
    ob.modifiers.new("Finish","WEIGHTED_NORMAL")
    ob.data.materials.append(mat(color,"Scarf" if knit else "Metal"))
    return ob


def torus(x,z,r,d,col,y=0):
    b.ops.mesh.primitive_torus_add(major_radius=r/50, minor_radius=d/50,major_segments=64,minor_segments=12)
    ob=b.context.object
    ob.parent,ob.location,ob.rotation_euler.x=parent,(x/50,y/50,z/50),pi/2
    for p in ob.data.polygons:
        p.use_smooth=True
    ob.data.materials.append(mat(col))


def star(x,z,r,y=0):
    for i in range(5):
        a=2*pi*i/5
        orb(x+.34*r*sin(a),z+.34*r*cos(a),r*.29,r*.633,gold,a,y=y)
    orb(x,z,r*.32,r*.32,"fff882",y=y-r*.21)


piece("beret")
orb(-6,57,65,21,"5379ef",-.174,35,knit=True)
orb(-15,77,6,6,night,-.27,knit=True)
stitch([(-47,39),(-14,38),(33,46),(46,50)],5,"223d97",-19)
orb(29,55,7,7,gold,depth=4,y=-33)
for name,col in [("cap",sky),("studiocap",night)]:
    piece(name)
    orb(0,48,54,34,col,depth=29,knit=True,base=42)
    # Straight lower rim, glossy bill and embroidered crown seam.
    band(0,46,109,48,17,col,r=8,knit=True)
    orb(14,39,62,7,"25409f" if name=="cap" else brass,.039,32,-35)
    stitch([(-39,38),(8,33),(64,34)],1.35,gold,-53)
    orb(0,82,6,4,gold)
    for side in (-1,1):
        stitch([(side*36,45),(side*28,68),(side*7,79)],1.11,"76b6ff",-22)
    star(0,61,13,-32)

piece("beanie")
orb(0,58,51,32,"d91f52",depth=32,knit=True,base=42)
orb(0,92,12,12,"fff6d7",knit=True)
band(0,44,114,49,22,"fe6577",r=11,knit=True)
for k in range(-5,6):
    stitch([(k*9,39),(k*9,49)],1.59,"fa9298",-25)
piece("sunhat")
orb(0,56,48,24,"ffb43f",depth=28,knit=True)
band(0,51,94,58,12,red,r=6)
orb(0,41,79,9,"ffd17a",-.034,47)
for i in range(4):
    orb(37+i*3,54+3*i,4,8,"ff786d",.6+i*.491,y=-33)
orb(36,52,5,5,gold,y=-37)
piece("holly")
for d in (-1,1):
    for j in range(2):
        orb(47+12*d,32+6*j,7,19,"12c974" if j else "128364",d*(.74+.671*j))
for x,z in [(38,23),(54,22),(46,30)]:
    orb(x,z,8,8,red,y=-13)
piece("crown")
for x in [-42,-21,0,21,42]:
    z=90 if not x else 76 if abs(x)==42 else 68
    band(x,(z+41)/2,24,17,z-41,gold,r=8,roll=x*.006)
    orb(x*1.17,z,6,6,"ffe968")
band(0,44,110,38,19,brass,r=8)
band(0,47,114,43,9,gold,r=4)
for x in (-34,0,34):
    orb(x,52,10,12,gold,y=-19)
    orb(x,52,7,9,red if not x else sky,y=-25)
piece("bloom")
for i in range(6):
    angle=i*pi/3
    orb(-51+12*cos(angle),25+12*sin(angle),8,10,"ff6e9a",pi/2-angle)
orb(-51,25,9,9,gold,y=-7)
for name,tone in [("glasses",night),("shades",gold)]:
    piece(name)
    for d in (-1,1):
        torus(26*d,0,22.9,3.54,tone)
        if name=="shades":
            orb(26*d,0,23,23,"19183d",depth=7)
        stitch([(26*d-14,4),(26*d-6,13)],1.62,ice,-8)
        orb(50*d,3,4,3,gold)
    stitch([(-5,1),(0,5),(5,1)],2.61,tone)
piece("blush")
for d in (-1,1):
    orb(44*d,-18,11,6,"ff7680")
    for x in (-3,3):
        orb(44*d+x,-17,1.3,3,"ffb5af",.45,y=-7)
piece("earrings")
for d in (-1,1):
    orb(59*d,-15,4,4,gold)
    torus(59*d,-26,9,2.01,gold)
    orb(59*d,-36,6,8,"f9f2d6")
for name,col in [("ribbon",red),("scarf","209dff"),("velvet","9238c1")]:
    piece(name)
    if name!="ribbon":
        band(25,-29,26,15,62,col,r=7,roll=-.33,knit=True)
        for i in range(2):
            band(32+i*2,-43-7*i,27,19,4,gold,r=1.5,roll=-.33)
    band(0,-4,115,31,15 if name=="ribbon" else 24,col,y=-10,r=11,knit=True)
    orb(-21,-5,9,9,gold,y=-25)
    orb(-21,-5,5,5,mint,y=-30)
piece("bowtie")
for d in [-1,1]:
    orb(19*d,-3,19,17,"f62048",d*.19,knit=True)
    stitch([(d*7,-3),(d*23,2)],1.6,"c31935",-11)
orb(0,-4,11,11,"fd4859",y=-10)
for name,col in [("trench","df9e4b"),("hoodie",sky),("linen","fff3d4"),("wrap","e6454a"),("cape","a92346"),("nightjacket",night)]:
    piece(name)
    ball("Scarf",(0,0,-.731),(1.205,.59,.878),col,parent,taper=-.148)
    band(0,-52,109,42,61,col,r=20,knit=True)
    if name=="hoodie":
        for d in (-1,1):
            stitch([(d*29,-7),(d*14,-19),(d*16,-37)],2.2,ice,-32)
        band(0,-58,58,14,24,"0e4bb9",y=-29,r=7,knit=True)
    else:
        for d in (-1,1):
            band(d*22,-12,56,14,13,"ffedc5" if name!="linen" else "ffc069",y=-31,r=6,roll=-d*.68)
        for i in range(3):
            orb(0,-35-i*16,4,4,gold,y=-35)
    if name in ("cape","wrap"):
        for d in [-1,1]:
            orb(57*d,-44,17,46,col,-d*.4,knit=True)
piece("star")
star(55,4,26)
piece("satchel")
stitch([(-45,-2),(0,-31),(52,-60)],6,"71392a",0)
band(47,-49,66,21,53,"9a4c27",y=-16,r=7)
band(47,-38,68,16,27,"d67e39",y=-25,r=7)
band(47,-51,14,9,14,gold,y=-34,r=3)
piece("snow")
for i in range(6):
    a=pi*i/3
    stitch([(48,-23),(48+23*sin(a),-23+23*cos(a))],2.47,"92e4ff",0)
    orb(48+18*sin(a),-23+18*cos(a),4,4,ice)
orb(48,-23,6,6,ice,y=-4)
piece("lantern")
torus(62,11,7,1.8,gold)
band(62,-15,33,24,37,"ffde66",r=8)
for d in [-1,1]:
    band(62,-15+19*d,44,32,12,red,r=5)
    stitch([(62+d*11,5),(62+d*11,-35)],1.7,brass)
orb(62,-42,5,8,gold)
piece("signet")
torus(-48,-34,17,4,gold)
band(-48,-27,25,12,24,brass,y=-12,r=4,roll=.77)
orb(-48,-26,10,10,mint,y=-19)
for name in ["micpin","goldmic"]:
    piece(name)
    c=gold if name=="goldmic" else "42cddf"
    band(53,-15,25,20,37,c,r=10)
    for i in range(3):
        band(53,-7-i*7,16,6,3,night,y=-10,r=1)
    stitch([(34,-18),(38,-35),(53,-41),(68,-35),(72,-18)],3.7,c,1)
    band(53,-47,8,9,23,c,r=3)
    band(53,-59,28,12,6,c,r=3)
piece("pin")
for d in (-1,1):
    band(49+9*d,-47,18,8,40,red,y=5,r=2,roll=-.34*d)
orb(49,-22,27,27,gold,depth=9)
orb(49,-22,23,23,night,depth=8,y=-5)

assert len(parts) == 30
(out/"pieces.json").write_text(json.dumps(list(parts)))
for i, (name, mount) in enumerate(parts.items()):
    for ob in s.objects:
        if ob.type in ('MESH','CURVE'):
            ob.hide_render = ob.parent != mount
    s.render.filepath=str(out / f"piece-{i:02}.png")
    b.ops.render.render(write_still=True)
