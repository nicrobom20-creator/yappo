"""Blender 4.3. A London sunset and a separately composited cafe counter.
Run in background with -- window|counter|walnut|apron output.png [width]."""
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

mode, target, *size = sys.argv[sys.argv.index("--")+1:]
sys.path.insert(0, str(Path(__file__).parent))
from studio_rig import aim, s
from character_finish import coat, rgb

rand = random.Random(127)
width = int(size[0]) if size else 960
window = mode == "window"
height = 12 if window else 4.6
s.render.resolution_x = width
s.render.resolution_y = round(height/10*width)
s.camera.data.ortho_scale = max(10, height)
s.camera.location = (0,-29,height/2+(0 if window else 7))
aim(s.camera, (0,0,height/2))
s.cycles.samples = 8
s.cycles.use_adaptive_sampling = False
s.render.filepath = str(Path(target).resolve())


def place(mesh, loc, tint, gloss="velvet"):
    o = bpy.data.objects.new("London", mesh)
    s.collection.objects.link(o)
    o.location = loc
    return coat(o,tint,gloss)


def block(x,y,z, w,d,h, tint, edge=.025, gloss="velvet"):
    data = bpy.data.meshes.new("Block")
    data.from_pydata([(i*w/2,j*d/2,k*h/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],[],
                      [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
    o = place(data,(x,y,z),tint,gloss)
    if edge:
        bev = o.modifiers.new("Rolled edge","BEVEL")
        bev.width, bev.segments = edge, 4
        o.modifiers.new("Trim","WEIGHTED_NORMAL")
    return o


def lathe(x,y,z, profile, tint, gloss="velvet", n=48):
    pts = [(r*cos(i*2*pi/n),r*sin(i*2*pi/n),h) for r,h in profile for i in range(n)]
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
             for j in range(len(profile)-1) for i in range(n)]
    data = bpy.data.meshes.new("Turned")
    data.from_pydata(pts,[],faces)
    for p in data.polygons:
        p.use_smooth = True
    return place(data,(x,y,z),tint,gloss)


def orb(x,y,z,w,d,h,tint,gloss="velvet",angle=0):
    profile = [(cos(i*pi/20),sin(i*pi/20)) for i in range(-10,11)]
    obj = lathe(x,y,z,profile,tint,gloss,32)
    obj.scale = (w,d,h)
    obj.rotation_euler.y = angle
    return obj


def pipe(points,r,tint,gloss="velvet"):
    data = bpy.data.curves.new("Sweep","CURVE")
    data.dimensions = '3D'
    data.bevel_depth, data.bevel_resolution = r, 4
    path = data.splines.new('POLY')
    path.points.add(len(points)-1)
    for point, co in zip(path.points,points):
        point.co = (*co,1)
    return place(data,(0,0,0),tint,gloss)


def planter(x,y,z,scale):
    lathe(x,y,z,[(.38,0),(.49,.75),(.55,.78),(.55,.92),(0,.93)],"b75543").scale = (scale,)*3
    for i in range(20):
        a = i*2*pi/7.4
        r = scale*(.3+.46*i/20)
        leaf = orb(x+sin(a)*r,y+cos(a)*r,z+scale*(1.74-.65*i/20),
                   .235*scale,.123*scale,.69*scale,
                   rand.choice(["187363","379773","799a39","6fb657","3a8258"]),angle=.1+i*.086)
        leaf.rotation_euler.z = a-pi/2


def skyline():
    sky = block(0,13,6,11,.1,12.5,"feadb4",0)
    mat = bpy.data.materials.new("Sunset")
    mat.use_nodes = True
    tree = mat.node_tree
    def node(t):
        return tree.nodes.new("ShaderNode"+t)
    axis, ramp, color = node("SeparateXYZ"), node("ValToRGB"), node("Emission")
    blend = ramp.color_ramp
    blend.interpolation = 'B_SPLINE'
    blend.elements[0].color, blend.elements[1].color = rgb("ed7777"),rgb("313076")
    for pos,hue in [(.25,"ff9273"),(.44,"ffdfa3"),(.56,"ffafa1"),(.7,"c080cf"),(.84,"5851af")]:
        blend.elements.new(pos).color = rgb(hue)
    link = tree.links.new
    link(node("TexCoord").outputs["Generated"],axis.inputs[0])
    link(axis.outputs["Z"],ramp.inputs[0])
    link(ramp.outputs[0],color.inputs[0])
    link(color.outputs[0],tree.nodes.get("Material Output").inputs[0])
    sky.data.materials[0] = mat
    orb(-2.39,12.6,6.1,1.23,.1,1.23,"fff1ba","glow")
    for x,z,w in ((-3.8,6.64,1.1),(1.6,7.24,.8),(-1.5,8.29,.53),(3.1,5.5,.96)):
        for i in range(8):
            orb(x+rand.uniform(-1,1)*w,11+i*.09,z+rand.uniform(-.1,.1),w*rand.uniform(.3,.62),.1,
                w*rand.uniform(.12,.34),"ffcec0","glow")
    for i in range(50):
        r = rand.uniform(.008,.025)
        orb(rand.uniform(-5,5),10,rand.uniform(7.5,12),r,.022,r,"ffe5ad","glow")
    for level in range(3):
        for i in range(19):
            x,y = i*.6-5.3,9.3-1.42*level+.21*(i%2)
            h = rand.uniform(3.96,5.54)-.86*level
            hue = rand.choice([["e797a0","ed9992"],["b67499","b37594"],["614e81","745783"]][level])
            block(x,y,h/2,.67,.42,h,hue,0,"glow")
            block(x+.12,y,h,.122,.18,.51,hue,0,"glow")
            block(x,y,h,.72,.56,.14,hue,0,"glow")
            for j in range(6):
                if rand.random() < .5:
                    block(x-.14+.28*(j%2),y-.24,h-.27-(j//2)*.34,.116,.025,.166,
                          "ffd68a" if level else "ffb491",.022,"glow")
    # Clock, lantern and bell tower. Viewport space is 10 x 12.
    x = 2.77
    block(x,4,3.83,1.19,.96,5.56,"9c586f")
    for i in range(6):
        block(x-.55+i*.22,3.48,4.27,.079,.095,3.43,"ffb364")
        block(x-.55+i*.22,3.48,6.22,.065,.09,.38,"ffe587",0,"glow")
    for h in (4.4,5.75,6.42,7.93,8.67):
        block(x,3.9,h,1.61 if h<8 else .99,1.34,.126,"542f59")
        block(x,3.9,h+.06,1.68 if h<8 else 1.08,1.35,.067,"ffc374")
    block(x,3.87,7.18,1.53,1.12,1.48,"ac5b60")
    for side in (-.68,.68):
        block(x+side,3.25,7.27,.103,.16,1.95,"ffbf66")
        lathe(x+side,3.25,8.2,[(.073,0),(0,.41)],"403159")
    for i,(r,hue) in enumerate(((.678,"43254b"),(.617,"ffd064"),(.567,"fff6b8"))):
        orb(x,3.25-.09*i,7.21,r,.091,r,hue,"glow")
    for i in range(12):
        a = i*pi/6
        block(x+.498*sin(a),2.95,7.21+.498*cos(a),.045,.055,.113,"60345e",.015,"glow").rotation_euler.y = a
    for angle,r in ((-.99,.345),(.98,.406)):
        pipe([(x,2.88,7.21),(x+r*sin(angle),2.88,7.21+r*cos(angle))],.041,"472244","glow")
    orb(x,2.84,7.21,.082,.046,.082,"a24b49","glow")
    for base,r,h in ((8,.77,.57),(8.7,.49,1.52)):
        roof = lathe(x,4,base,[(r,0),(r*.74,.16*h),(r*.1,h)],"433261",n=4)
        roof.rotation_euler.z = pi/4
        roof.scale.x = 1.49
    block(x,4,8.53,.76,.76,.44,"793f61")
    for k in (-1,0,1):
        block(x+k*.214,3.58,8.53,.105,.061,.284,"ffdb8d",.024,"glow")
    orb(x,4,10.22,.077,.077,.077,"ffb942")
    pipe([(x,4,10.2),(x,4,10.68)],.02,"784674")


def interior():
    # Walnut arched window and a fine brass inner bead.
    for r,y,width,color in [(4.61,.71,.46,"332039"),(4.29,.45,.147,"8b4342"),(4.13,.37,.036,"ffbb65")]:
        pipe([(-r,y,0)]+[(r*cos(a*pi/96),y,6.94+r*sin(a*pi/96)) for a in range(96,-1,-1)]
              +[(r,y,0)],width,color)
    for sign in (-1,1):
        block(sign*5,1.22,5.5,1.18,.44,13,"58263a")
        block(sign*3.94,.27,2.09,2.28,.6,.23,"aa503a")
        planter(sign*4.29,-.19,2.16,1.02 if sign==1 else 1.22)
    # Fill the spandrels outside the arch, with soft brass trim.
    for sign in (-1,1):
        for i in range(28):
            x = .083 + i*.182
            z = 6.94 + max(0,4.52**2-x*x)**.5
            block(sign*x,1.3,z+3.1,.19,.3,6.3,"44203a",0,"glow")
        for i in range(17):
            t = i*.076
            orb(sign*(4.88-.94*t*t),-.72,7.53+3.15*t,.205,.28,.463,
                rand.choice(["185461","1b7274","46975b","7a983b"]),angle=sign*rand.uniform(-1.43,1.21))
    # Pendant with a scalloped copper shade.
    x = -3.23
    pipe([(x,-.5,12),(x,-.5,8.54)],.046,"382238")
    orb(x,-.5,7.34,.45,.44,.49,"fff9b8","glow")
    lathe(x,-.5,7.2,[(1.014,.1),(1.04,.22),(.734,.47),(.59,.83),(.2,1.26),(0,1.26)],"d7633a","glaze")
    lathe(x,-.5,7.2,[(1.05,.11),(1.05,.18),(1,.2)],"ffcb58")
    lathe(x,-.5,8.3,[(.32,0),(.29,.25),(.20,.29),(.196,.42),(0,.43)],"e6a543","glaze")
    def cord(i):
        return (-5+10*i,-.98,9.37+3.3*(i-.54)**2+.81*i)
    pipe([cord(i/48) for i in range(49)],.025,"50284b")
    for i in range(12):
        x,y,z = cord((i+.5)/12)
        orb(x,y,z-.047,.068,.07,.092,"782747")
        orb(x,y,z-.198,.132,.13,.159,"ffea86","glow")


if window:
    # Defocus the distance a little to keep the actor in front of the window.
    s.use_nodes = True
    tree = s.node_tree
    tree.nodes.clear()
    source = tree.nodes.new("CompositorNodeRLayers")
    glow = tree.nodes.new("CompositorNodeGlare")
    glow.glare_type = 'FOG_GLOW'
    glow.threshold = .65
    glow.quality = 'HIGH'
    glow.size = 7
    glow.mix = -.11
    blur = tree.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.size_x = blur.size_y = max(2, round(width*.0065))
    result = tree.nodes.new("CompositorNodeComposite")
    for a,b in ((source,glow),(glow,blur),(blur,result)):
        tree.links.new(a.outputs["Image"],b.inputs["Image"])
    skyline()
    interior()
    bpy.ops.render.render(write_still=True)


def desk():
    # A softly bevelled walnut counter. Its back edge hides only the feet.
    block(0,0,.295,11,5.75,1.08,"8e3724",.139)
    for i, tint in enumerate(["df8145","efa05e","ed9450","e88547","e78a48","f29b55"]):
        block(0,-2.36+i*.79,.846,10.48,.788,.16,tint,.042)
        for j in range(9):
            x,y = rand.uniform(-5,5),rand.uniform(-.35,.35)-2.36+i*.79
            orb(x,y,.926,.54,.017,.002,"dd7849")
    block(0,-2.755,.652,10.48,.072,.054,"ffb745")
    if mode == "walnut":
        return
    # Takeaway cup with a green sleeve and a gold heart in relief.
    x,y,z = -3.2,-.77,.91
    orb(x+.14,y,.931,1.06,.87,.008,"b14c2b")
    lathe(x,y,z,[(0,0),(.59,0),(.64,.066),(.839,2.1),(0,2.1)],"fff1c8")
    lathe(x,y,z,[(.67,.43),(.738,.45),(.845,1.644),(.795,1.69)],"0b9a87")
    for h,r in [(.53,.749),(1.54,.844)]:
        lathe(x,y,z,[(r,h),(r,h+.026)],"ffde81")
    lathe(x,y,z,[(.787,1.985),(.94,2.011),(.945,2.16),(.846,2.201),(.784,2.38),(.751,2.4),(0,2.4)],"10435a","glaze")
    lathe(x,y,z,[(.951,2.04),(.95,2.111)],"39b7a3")
    lathe(x,y,z,[(.59,2.39),(.55,2.44),(.47,2.43),(.43,2.4)],"407988")
    for side in (-1,1):
        spot = orb(x+side*.115,y-.791,z+1.106,.151,.044,.274,"ffce57","glaze",.752*side)
        spot.rotation_euler.x = .085
    # Crescent croissant baked in overlapping segments. The top seam is scored.
    x,y = 3.21,-.78
    lathe(x,y,.928,[(0,0),(1.08,.01),(1.74,.19),(1.76,.29),(1.74,.32),(1.37,.23),(.93,.14),(0,.14)],
          "fff0cc","glaze",96)
    lathe(x,y,.928,[(1.76,.251),(1.766,.305),(1.735,.325)],"49bbbc",n=96)
    for i in (-4,4,-3,3,-2,2,-1,1,0):
        a = i*.322
        h = .671-abs(i)*.134
        xx, yy = x+1.31*sin(a), y+1.22*cos(a)-.82
        dough = orb(xx,yy,1.092+h*.67,.451-abs(i)*.066,h*1.14,h,
                    "f09922" if i%2 else "eb791f","glaze")
        dough.rotation_euler.z = -a
        for sign in (-1,1):
            fold = orb(xx+.182*sign*cos(a),yy-.182*sign*sin(a),1.112+h*.67,
                       .089,h*1.097,h*.93,"ffc456" if abs(i)<3 else "ed882a")
            fold.rotation_euler.z = -a
        for j in range(3):
            block(xx+rand.uniform(-.12,.12),yy-.19,1.079+h*1.66,.044,.11,.015,
                  "ffe7a6",.005).rotation_euler.z = rand.uniform(-1.,1.)
    for x,y,a in ((-1.6,-1.47,-.74),(-2.04,-1.88,.67),(1.46,-1.94,.53),(4.94,-1.72,.52)):
        b = orb(x,y,1.023,.149,.242,.11,"5d2821","glaze")
        b.rotation_euler.z = a
        line = orb(x,y,1.127,.023,.174,.019,"ed9561")
        line.rotation_euler.z = a


def apron():
    # Match the orthographic view of the parrot in joint-passes.py.
    s.render.resolution_y = width
    s.camera.location = (0,-13,3.35)
    aim(s.camera,(0,0,2.095))
    s.camera.data.ortho_scale = 4.77
    from studio_rig import root
    group = root("Apron",(0,0,0))
    def fabric(x,z):
        f = (z-1.046)/.854
        return (x, .051-.802*max(.025,1-(x/(.944*(1-.143*f)))**2-f*f)**.5-.036,z)
    for side in (-1,1):
        strap = [fabric(side*(.49+.12*t/12),1.11+.45*t/12) for t in range(13)]
        pipe(strap,.098,"116967")
        pin = fabric(side*.513,1.173)
        orb(pin[0],pin[1]-.1,pin[2],.067,.046,.069,"ffb43b","glaze")
    n = 36
    points = []
    for j in range(n+1):
        for i in range(n+1):
            t = j/n
            z = .427+.766*t
            x = ((i/n)*2-1)*(.68-.11*t+.05*cos(t*pi))
            if t>.5:
                z += .141*((2*i/n-1)**2)*(t-.5)*2
            points.append(fabric(x,z))
    faces = [(a,a+1,a+n+2,a+n+1) for a in range((n+1)*n) if (a+1)%(n+1)]
    data = bpy.data.meshes.new("Canvas")
    data.from_pydata(points,[],faces)
    for poly in data.polygons:
        poly.use_smooth = True
    place(data,(0,0,0),"168b84")
    pipe(points[-n-1:],.036,"53c7a6")
    for x,y,z in points[-n-1::3]:
        orb(x,y-.025,z-.08,.026,.008,.009,"ffebb8")
    for side in (-1,1):
        orb(side*.068,-.802,.903,.102,.049,.177,"ffca52","glaze",side*.782)
    for ob in s.objects:
        if ob.type in ("MESH","CURVE"):
            ob.parent = group
    group.rotation_euler.z = .12


if not window:
    if mode == "apron":
        apron()
    else:
        desk()
    bpy.ops.render.render(write_still=True)
