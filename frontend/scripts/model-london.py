"""Model and photograph the entrance to Yappo Coffee in Blender 4.3.

blender -b -t 3 --python-exit-code 1 -P scripts/model-london.py -- <folder> [width] [samples] [day|dusk]
Frame 1 is the still. Frames 1–17 move through the awning towards the window.
The baked title is geometry in the sky, occluded by the roofs and clock tower.
"""
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

directory, *args = sys.argv[sys.argv.index("--") + 1:]
day = len(args) > 2 and args[2] == "day"
out = Path(directory).resolve()
out.mkdir(parents=True, exist_ok=True)
width = int(args[0]) if args else 960
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.render.film_transparent = False
s.cycles.samples = int(args[1]) if len(args) > 1 else 18
s.cycles.use_adaptive_sampling = False
s.cycles.use_denoising = False
s.cycles.max_bounces = 3
s.cycles.diffuse_bounces = 1
s.cycles.glossy_bounces = 2
s.render.use_persistent_data = True
s.render.resolution_percentage = 100
s.render.resolution_x = width
s.render.resolution_y = round(width*1.25)
s.render.fps = 30
s.frame_end = 17
s.world = bpy.data.worlds.new("Blue hour")
s.world.color = (.58,.76,.98) if day else (.19,.23,.49)
s.view_settings.view_transform = 'AgX'
s.cycles.sample_clamp_indirect = 2.5
s.view_settings.look = 'AgX - Medium High Contrast'
rng = random.Random(266)
materials = {}


def linear(h):
    return tuple((int(h[i:i+2],16)/255)**2.2 for i in [0,2,4])


def surface(h, light=0, metal=0, gloss=.42):
    m = bpy.data.materials.new(h)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*linear(h),1)
    p.inputs['Roughness'].default_value = gloss
    p.inputs['Metallic'].default_value = metal
    if light:
        p.inputs['Emission Color'].default_value = (*linear(h),1)
        p.inputs['Emission Strength'].default_value = light
        m.cycles.emission_sampling = 'NONE'
    return m


def group(name):
    global collection
    collection = bpy.data.collections.new(name)
    s.collection.children.link(collection)


def add(name, data, pos, tint=None):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = pos
    if tint:
        if isinstance(tint, str):
            if tint not in materials:
                materials[tint] = surface(tint)
            tint = materials[tint]
        data.materials.append(tint)
    return obj


def mesh(name, pos, verts, faces, tint, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    obj = add(name,data,pos,tint)
    if bevel:
        bev = obj.modifiers.new('Roundover','BEVEL')
        bev.segments, bev.width = 3, bevel
        obj.modifiers.new('Polish','WEIGHTED_NORMAL')
    return obj


def box(x,y,z,w,d,h,tint,bevel=.025,top=1):
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    verts = [(a*w*t/2,b*d*t/2,k*h/2) for k,t in ((-1,1),(1,top)) for a,b in corners]
    faces = [(3,2,1,0),(4,5,6,7)] + [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    return mesh('Joinery',(x,y,z),verts,faces,tint,bevel)


def turn(x,y,z,profile,tint,n=24):
    verts = [(r*cos(i*2*pi/n),r*sin(i*2*pi/n),k) for r,k in profile for i in range(n)]
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
             for j in range(len(profile)-1) for i in range(n)]
    o = mesh("Turned",(x,y,z),verts,faces,tint)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def orb(x,y,z,r,tint):
    return turn(x,y,z,[(r*cos(i*pi/10),r*sin(i*pi/10)) for i in range(-5,6)],tint,16)


def line(pts,r,tint):
    path = bpy.data.curves.new('Piping','CURVE')
    path.dimensions = '3D'
    path.bevel_depth, path.bevel_resolution = r, 2
    spline = path.splines.new('POLY')
    spline.points.add(len(pts)-1)
    for p,v in zip(spline.points,pts):
        p.co = (*v,1)
    return add("Piping",path,(0,0,0),tint)


def arc(x,y,z,r,tint,radius=.035,angle=0,span=pi):
    line([(x+r*cos(a),y,z+r*sin(a)) for a in (angle+i*span/48 for i in range(49))],radius,tint)


def lettering(x,y,z,text,size,tint,font='NimbusRoman-Bold',spacing=1.):
    data = bpy.data.curves.new(text, 'FONT')
    data.body = text
    data.align_x, data.align_y = 'CENTER','CENTER'
    data.size, data.space_character = size, spacing
    data.extrude, data.bevel_depth = .007, .004
    file = Path('/usr/share/fonts/opentype/urw-base35') / (font+'.otf')
    if file.exists():
        data.font = bpy.data.fonts.load(str(file),check_existing=True)
    obj = add(text,data,(x,y,z),tint)
    obj.rotation_euler.x = pi/2
    return obj


def lamp(pos,h,power,size,target=None):
    data = bpy.data.lights.new('Softbox','AREA' if target else 'POINT')
    data.energy, data.color = power, linear(h)
    obj = add('Light',data,pos)
    if target:
        data.shape, data.size = 'DISK',size
        obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    else:
        data.shadow_soft_size = size


group("01 · Dolly")
cam = add("Doorway",bpy.data.cameras.new("London"),(0,-15,3.8))
s.camera = cam
cam.data.lens = cam.data.sensor_height/0.7
cam.data.sensor_fit = 'VERTICAL'
for frame,pos,focus in [(1,(0,-15,3.8),(0,0,3.8)),(17,(.26,-1.7,2.38),(.26,0,2.36))]:
    cam.location = pos
    cam.rotation_euler = (Vector(focus)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.keyframe_insert('location',frame=frame)
    cam.keyframe_insert('rotation_euler',frame=frame)
s.frame_set(1)
gold = surface('ffbd52',.13,.53,.27)
light = surface('ffecbe',2.4) if day else surface('ffce68',7)
ivory = surface('fff2c9',2.2)
glass = surface('ffd37d',.87) if day else surface('ff982b',1.64)
warm = surface('ffa953',.78) if day else surface('ff7141',1.45)
jade, pine, ink = '138882','115054','142340'

group("02 · Sky")
sky = surface('000000',1)
n = sky.node_tree
uv = n.nodes.new('ShaderNodeTexCoord')
split = n.nodes.new('ShaderNodeSeparateXYZ')
ramp = n.nodes.new('ShaderNodeValToRGB')
n.links.new(uv.outputs['Generated'],split.inputs[0])
n.links.new(split.outputs[2],ramp.inputs[0])
n.links.new(ramp.outputs[0],n.nodes['Principled BSDF'].inputs['Emission Color'])
stops = ramp.color_ramp.elements
stops.remove(stops[1])
colors = (['ffdc9b','ffdeb1','93dbec','3988d1','1856af','0b326f'] if day else
          ['ff8350','ff9162','f18093','8044ad','303485','12184e'])
for i,(k,h) in enumerate(zip((0,.50,.60,.73,.89,1),colors)):
    e = stops.new(k) if i else stops[0]
    e.position,e.color = k,(*linear(h),1)
box(0,30,3.8,45,.1,33,sky,0)
for i in range(75):
    x,z = rng.uniform(-12,12),rng.uniform(6,19)
    r = rng.uniform(.012,.045)
    if day:
        continue
    orb(x,28,z,r,ivory)
    if i%10 == 0:
        for a,b in ((.05,.25),(.16,.06)):
            orb(x,28,z,1,ivory).scale = (a,.03,b)
# Project the title at the edge of the skyline, leaving room above for Telegram.
lettering(-.94,19,9.72,'London',4.98,ivory,spacing=.975)

# Keep the sunset and daylight shots on identical camera marks.
haze = surface('fff6e3',.93) if day else surface('fb959c',.68)
if day:
    for x,z,k in ((-9.78,9.42,.97),(-3.64,7.81,.81),(5.61,7.40,.89),(9.22,12.92,1.32)):
        for i,r in enumerate((.42,.68,1.11,.61,.41)):
            orb(x+k*(i-2)*.74,22,z+k*(r-.48)*.57,r*k,haze).scale = (1.42,1,.61)

for x,z,k in ((-8.3,7.15,.82),(-1.3,6.45,.59),(4.43,7.31,.45)):
    for i,r in enumerate((.39,.67,.91,.56,.27)):
        orb(x+k*(i-2)*.73,23,z+k*(r-.48),r*k,haze).scale = (1.69,1,.62)
for x,z,k in ((-4.91,7,.13),(-4.38,7.13,.089),(-4.29,6.86,.11)):
    line([(x+i*k*.5,12,z+k*(.8*abs(i)-.23*i*i+i*.21)) for i in range(-2,3)],.026,pine)

group("03 · Elizabeth Tower")
x,y = 4.94,10
bronze = surface('da7842',.22,.18)
slate = '393766'
box(x,y,3.45,1.52,1.52,6.9,bronze,.045)
for i in range(7):
    box(x-.66+i*.22,y-.77,4,.098,.086,4.7,slate)
    box(x-.66+i*.22,y-.819,4,.037,.05,4.65,glass)
for z,w,t in [(6.33,1.92,slate),(6.44,2,gold),(6.55,1.77,bronze),
              (8.23,1.9,gold),(8.38,1.98,slate),(8.55,1.79,bronze)]:
    box(x,y,z,w,w,.14,t)
box(x,y,7.37,1.73,1.73,1.68,slate)
for j in (-1,1):
    box(x+j*.867,y-.864,7.46,.123,.14,2.45,gold)
    box(x+j*.867,y-.864,8.94,.18,.18,.72,slate,top=.04)
for r,k,t in [(.79,0,gold),(.728,.05,ink),(.646,.1,light)]:
    turn(x,y-.88-k,7.39,[(r,0),(r,.03),(0,.03)],t,64).rotation_euler.x = pi/2
for i in range(12):
    a = 2*pi*i/12
    box(x+.538*sin(a),y-1.024,7.39+.538*cos(a),.045,.055,.132,ink,.01).rotation_euler.y=a
for a,l in ((-.95,.36),(.86,.504)):
    line([(x,y-1.07,7.39),(x+l*sin(a),y-1.07,7.39+l*cos(a))],.04,ink)
orb(x,y-1.07,7.39,.077,ink)
box(x,y,8.93,1.74,1.74,.72,slate,top=.61)
box(x,y,9.30,1.24,1.24,.099,gold)
box(x,y,9.61,.91,.91,.55,bronze)
for i in range(4):
    box(x-.35+i*.23,y-.456,9.61,.112,.045,.36,light)
box(x,y,10.69,1.27,1.27,1.72,slate,top=.03)
line([(x,y,11.38),(x,y,11.98)],.029,gold)
orb(x,y,11.7,.102,gold)
lamp((4,5,7.2),'ffb266',310,2,(x,y,8.2))

group("04 · Chimneypots")
for i in range(14):
    x = i*1.56-11
    y = rng.uniform(10.5,14)
    z = rng.uniform(4.5,6.1)
    t = rng.choice(['58355d','905074','76385d'])
    box(x,y,z/2,1.61,1.9,z,t)
    box(x,y,z+.38,1.86,2.15,.84,slate,top=.37)
    box(x-.37,y,z+1,.32,.41,1,t)
    box(x-.37,y,z+1.5,.4,.46,.188,t)
    for k in range(3):
        box(x-.51+k*.5,y-1,z-.55,.265,.123,.59,rng.choice([warm,glass,ink]))
# A few townhouses receding on the far side of the lane.
for i in range(3):
    x,y = -7.86+i*1.95,6+i*1.33
    box(x,y,2.51,2,2,5.02,'964f59')
    box(x,y,5.52,2.19,2.19,1.12,slate,top=.42)
    for j in range(2):
        for h in range(3):
            a,z = x-.45+j*.9,1.07+h*1.59
            box(a,y-1,z,.61,.12,1,ink)
            box(a,y-1.08,z,.51,.077,.88,glass if (i+j+h)%3 else warm)
            box(a,y-1.123,z,.056,.06,.93,ink)
            box(a,y-1.124,z,.57,.06,.057,ink)
            box(a,y-1.13,z-.535,.8,.24,.13,'f2a270')

group("05 · Coffee house")
# Shopfront, timber pilasters, mouldings and a glowing fanlight.
box(.76,1.66,2.4,6.99,3.32,4.8,pine,.082)
for z,w,d,h,t in [(.22,7,.28,.39,ink),(.44,7.03,.29,.07,gold),(3.96,7.14,.42,.18,jade),
                   (4.38,7.18,.43,.75,pine),(4.78,7.32,.56,.11,gold),(4.94,7.49,.72,.24,jade),
                   (5.105,7.32,.53,.098,pine)]:
    box(.76,0,z,w,d,h,t)
for x in (-2.47,1.87,3.91):
    box(x,-.136,1.99,.375,.421,3.89,jade,.064)
    for z in (.38,3.74):
        box(x,-.12,z,.492,.53,.52,pine,.045)
        box(x,-.125,z+(.26 if z<1 else -.26),.529,.56,.114,gold)
    for a in (-1,0,1):
        box(x+.092*a,-.349,2,.046,.054,2.44,pine)
box(-.26,-.041,2.21,3.91,.068,3.44,ink)
box(-.26,-.09,2.27,3.657,.1,3.17,warm)
for i in range(7):
    box(-1.85+i*.53,-.147,2.1,.506,.031,2.5,glass,.001)
for i in range(3):
    x = -.26+(i-1)*1.063
    arc(x,-.209,2.41,1.056,ink,.071)
    arc(x,-.209,2.41,1.006,gold,.021)
    for j in (-1,1):
        box(x+j*1.056,-.201,1.57,.097,.088,1.74,ink)
box(-.26,-.209,2.41,3.92,.1,.093,ink)
box(-.26,-.209,.756,4,.34,.18,jade)
box(-.26,-.209,.826,4.05,.36,.069,gold)
for x in (-1.54,.99):
    line([(x,-.18,3.7),(x,-.18,2.28)],.018,ink)
    turn(x,-.19,2.1,[(.286,0),(.287,.036),(.154,.173),(.1,.26),(.051,.29)],pine)
    orb(x,-.191,2.12,.113,light)
    lamp((x,-.52,1.98),'ff9137',47,.41)
# The paneled door and brass handle.
box(2.88,-.093,1.97,1.586,.189,3.94,ink)
box(2.88,-.184,1.96,1.431,.105,3.82,jade)
box(2.88,-.26,2.42,1.197,.082,2.52,pine)
box(2.88,-.308,2.42,1.064,.039,2.35,warm)
for x in (2.69,3.07):
    box(x,-.343,2.42,.049,.048,2.43,pine)
    box(x+.117*(1 if x>2.9 else -1),-.237,.74,.54,.145,.652,pine,.039)
for z in (2.04,2.84):
    box(2.88,-.343,z,1.143,.047,.051,pine)
orb(2.345,-.385,1.11,.102,gold)
box(2.88,-.398,.138,1.77,.756,.268,'865149',.053)
box(2.88,-.588,.09,1.935,.965,.18,'cc8359',.045)
lettering(.64,-.229,4.392,'YAPPO   COFFEE',.415,gold,'URWGothic-Demi',1.25)
for x in (-1.89,3.17):
    box(x,-.237,4.414,.156,.045,.156,gold).rotation_euler.y=pi/4
    box(x+(.403 if x>0 else -.403),-.23,4.414,.437,.056,.031,gold)

group("06 · Scalloped canopy")
for i in range(15):
    w = .492
    x = .76+(i-7)*w
    t = 'd02442' if i%2==0 else 'ffdfa6'
    shape = [(-.238-.895*sin(j*pi/20),4-.683*(1-cos(j*pi/20))) for j in range(11)]
    points = [(x+dx,y,z) for y,z in shape for dx in (-w/2,w/2)]
    canopy = mesh('Canvas',(0,0,0),points,[(j,j+1,j+3,j+2) for j in range(0,20,2)],t)
    canopy.modifiers.new('Canvas weight','SOLIDIFY').thickness = .026
    points = [(x+w/2*cos(a),-1.128,z) for a in (j*pi/16 for j in range(17)) for z in (3.324,3.217-.17*sin(a))]
    hem = mesh('Valance',(0,0,0),points,[(j,j+1,j+3,j+2) for j in range(0,32,2)],t)
    hem.modifiers.new('Lining','SOLIDIFY').thickness = .035
    line(points[1::2],.013,gold)
    orb(x,-1.089,3.004,.055,light)
lamp((.23,-.76,3.03),'ff9c49',133,3.9,(.23,-.8,0))

group("07 · Enamel sign")
x,y,z = -2.57,-1.69,3.04
line([(x,-.04,4.47),(x,-1.78,4.47)],.056,ink)
for side in (-1,1):
    a=x+side*.263
    line([(x,y,4.47),(a,y,4.308),(a,y,3.6)],.031,gold)
turn(x,y,z,[(0,-.09),(.651,-.09),(.705,-.04),(.705,.091),(.652,.14),(0,.14)],pine,64).rotation_euler.x=pi/2
arc(x,y-.14,z,.645,gold,.047,0,2*pi)
arc(x,y-.16,z,.567,gold,.012,0,2*pi)
arc(x+.249,y-.201,z-.048,.12,light,.03,-.52*pi,pi)
turn(x,y-.183,z-.281,[(0,0),(.09,0),(.177,.035),(.24,.161),(.26,.281),(0,.281)],ivory).scale.y=.257
box(x,y-.195,z-.306,.653,.062,.044,light,.022)
for i in (-1,0,1):
    line([(x+i*.133+.031*sin(k*.54),y-.204,z+.101+k*.023) for k in range(12)],.02,light)

group("08 · Rain on the pavement")
stone = [surface(h,0,.24,.18) for h in ('514773','62446a','453e6c','356087','795875')]
box(0,1,-.16,40,30,.207,ink)
for j in range(13):
    for i in range(14):
        box((i-6.5+j%2*.5)*.8,-4.65+j*.468,-.075,.794,.463,.146,rng.choice(stone),.037)
for i in range(16):
    box((i-7)*.81,-2.36,.018,.8,.329,.19,'735772',.03)
lamp((0,-.48,1.817),'ff8d38',196,2.91,(0,-3,0))


def flowers(x,y,z,k):
    turn(x,y,z,[(.26,0),(.39,.55),(.41,.565),(.41,.668),(0,.68)],'ba4b38').scale = (k,)*3
    for i in range(34):
        a,b = i*2.39,i/34
        loc = x+k*.48*b*cos(a),y+k*.48*b*sin(a),z+k*(1.12-.41*b)
        leaf = orb(*loc,.169*k,rng.choice(['259463','0c7458','459744','8db846']))
        leaf.scale = (.76,.74,2.252)
        leaf.rotation_euler = (1.39*b,.46,a+1.57)
        if i%2==0:
            xx,yy,zz = loc
            orb(xx,yy,zz+k*.301,k*.099,rng.choice(['fa376e','f99584','ffbf44']))

group("09 · Floral displays")
for x,y,k in ((-2.14,-.94,1.23),(-2.87,-.56,.844),(1.72,-.63,.88),(3.875,-.85,1.34)):
    flowers(x,y,0,k)

# Trailing foliage rooted in planters on the parapet.
for x,length in ((-2.67,1.42),(-2.39,.93),(-2.09,.46),(3.63,.88),(3.37,.52),(3.11,.29)):
    for i in range(round(12*length)):
        a = i*2.39
        z = 5.19-i*.082
        xx = x+.179*cos(a)+.056*sin(i)
        yy = -.565-.098*sin(a)-max(0,4.2-z)*1.7
        leaf = orb(xx,yy,z,rng.uniform(.081,.129),rng.choice(['278658','147664','48a160']))
        leaf.scale = (.84,.79,1.81)
        leaf.rotation_euler = (rng.random(),1.14*cos(a),.34)
        if i%4==0:
            orb(xx,yy-.104,z+.068,.078,'ff6474')
points = [(-5+i*.064,-.46,6.37-1.42*sin(i*pi/105)) for i in range(50)]
line(points,.012,ink)
for loc in points[::5]:
    orb(*loc,.044,light)

group("10 · Lights")
if day:
    lamp((-5,-6,9),'fff0cc',1860,2.5,(0,0,2.5))
else:
    lamp((-4,-5,9),'c2d6ff',801,5,(0,0,2.5))
lamp((5,-3,5.75),'bcecff' if day else 'ffab7c',533,4,(1,0,1))
lamp((-2,3,7),'ffedbe' if day else 'ff9671',1005,5,(0,-1,2))
lamp((-3.9,-2.17,3.47),'ff8f3d',164,1.23)
lamp((2.84,-.81,2.48),'ffad51',47,.42)
s.use_nodes = True
tree = s.node_tree
tree.nodes.clear()
source = tree.nodes.new("CompositorNodeRLayers")
glow = tree.nodes.new("CompositorNodeGlare")
glow.glare_type,glow.quality,glow.size = 'FOG_GLOW','HIGH',7
glow.threshold,glow.mix = 1.64,-.34
result = tree.nodes.new("CompositorNodeComposite")
tree.links.new(source.outputs["Image"],glow.inputs["Image"])
tree.links.new(glow.outputs["Image"],result.inputs["Image"])
s.render.filepath = '//london.png'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'London.blend'),compress=True)
bpy.ops.render.render(write_still=True)
