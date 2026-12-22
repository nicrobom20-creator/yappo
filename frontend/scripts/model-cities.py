"""Render Yappo's miniature night cities. Blender 4.3, background mode, -- out-dir [cities...]"""
from math import cos, sin, pi
from pathlib import Path
import random
import sys
import bpy as b
from mathutils import Vector

if not b.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background mode")
folder, *selection = sys.argv[sys.argv.index("--")+1:]
folder = Path(folder).resolve()
folder.mkdir(exist_ok=True, parents=True)
cities = """london newyork sydney rome edinburgh madrid mexico buenosaires barcelona seville
paris montreal brussels nice lyon berlin munich vienna salzburg hamburg beijing shanghai chengdu
hangzhou xian venice streets world""".split()
cache = {}


def rgb(h):
    return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)


def material(h):
    if h in cache:
        return cache[h]
    mat = b.data.materials.new(str(h))
    mat.use_nodes = True
    p = mat.node_tree.nodes.get('Principled BSDF')
    if isinstance(h, tuple):
        color, amount = h
        p.inputs['Base Color'].default_value = (0,0,0,1)
        p.inputs['Emission Color'].default_value = rgb(color)
        p.inputs['Emission Strength'].default_value = amount
    else:
        p.inputs['Base Color'].default_value = rgb(h)
        p.inputs['Roughness'].default_value = .64
    mat.cycles.emission_sampling = 'NONE'
    cache[h] = mat
    return mat


# Shared meshes keep the memory cost independent of the number of windows, lights and tiles.
def obj(mesh, pos, scale, color, angle=0):
    ob = b.data.objects.new('Miniature', mesh)
    s.collection.objects.link(ob)
    ob.location, ob.scale = pos, scale
    ob.rotation_euler.z = angle
    ob.material_slots[0].link = 'OBJECT'
    ob.material_slots[0].material = material(color)
    return ob


def box(x,y,z,w,d,h,c,a=0):
    return obj(cube,(x,y,z),(w,d,h),c,a)


def ball(x,y,z,w,d,h,c):
    return obj(sphere,(x,y,z),(w,d,h),c)


def post(x,y,z,r,h,c):
    return obj(cylinder,(x,y,z),(r,r,h),c)


def peak(x,y,z,r,h,c):
    return obj(cone,(x,y,z),(r,r,h),c)


def line(a,b,r,c):
    diff = Vector(b)-Vector(a)
    ob = obj(cylinder,(Vector(a)+Vector(b))*.5,(r,r,diff.length),c)
    ob.rotation_euler = diff.to_track_quat('Z','Y').to_euler()
    return ob


def lights(x,y,z,n,m,dx=.32,dz=.48,w=.116,h=.215,c=None):
    for i in range(n):
        for j in range(m):
            box(x+(i-(n-1)/2)*dx,y,z+j*dz,w,.032,h,c or pick((amber,lit,dark,peach,amber)))


def stage():
    global s,cube,sphere,cylinder,cone
    b.ops.wm.read_factory_settings(use_empty=True)
    s = b.context.scene
    cache.clear()
    s.render.engine = 'CYCLES'
    s.cycles.samples = 7
    s.cycles.max_bounces = 2
    s.cycles.diffuse_bounces = 0
    s.cycles.glossy_bounces = 1
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.render.resolution_x,s.render.resolution_y = 720,1368
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.world = b.data.worlds.new("Twilight")
    s.world.color = (.24,.21,.49)
    def mesh(op,**kwargs):
        op(**kwargs)
        o = b.context.object
        data = o.data
        data.materials.append(material(dark))
        b.data.objects.remove(o,do_unlink=True)
        return data
    cube = mesh(b.ops.mesh.primitive_cube_add,size=1)
    sphere = mesh(b.ops.mesh.primitive_uv_sphere_add, segments=32, ring_count=18)
    cylinder = mesh(b.ops.mesh.primitive_cylinder_add,vertices=20,depth=1)
    cone = mesh(b.ops.mesh.primitive_cone_add,vertices=18,depth=1)
    for face in sphere.polygons:
        face.use_smooth=True
    b.ops.object.camera_add(location=(0,-55.5,13.4))
    s.camera=b.context.object
    s.camera.data.type='ORTHO'
    s.camera.data.ortho_scale=22.8
    s.camera.rotation_euler=Vector((0,37,-6.8)).to_track_quat('-Z','Y').to_euler()
    for pos,power,tint in [((-6,-6,9),2.65,(1,.6,.35)), ((5,2,7),2.6,(.43,.57,1))]:
        b.ops.object.light_add(type='SUN',location=pos)
        sun=b.context.object
        sun.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        sun.data.energy, sun.data.color = power,tint
        sun.data.angle=.11
    s.use_nodes=True
    tree=s.node_tree
    glare=tree.nodes.new('CompositorNodeGlare')
    glare.glare_type='FOG_GLOW'
    glare.quality='HIGH'
    glare.size=7
    glare.threshold=1
    tree.links.new(tree.nodes.get('Render Layers').outputs['Image'],glare.inputs[0])
    tree.links.new(glare.outputs[0],tree.nodes.get('Composite').inputs[0])


def sky():
    mat=material(("1e254e",1))
    tree=mat.node_tree
    coords=tree.nodes.new('ShaderNodeTexCoord')
    xyz=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coords.outputs['Generated'],xyz.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation='EASE'
    stops=[(0,"ff9657"),(.12,"ff8064"),(.24,skyline),(.41,sunset),(.61,"283680"),(.86,"111946"),(1,"080c22")]
    for i,(z,h) in enumerate(stops):
        el=ramp.color_ramp.elements[i] if i<2 else ramp.color_ramp.elements.new(z)
        el.position,el.color=z,rgb(h)
    tree.links.new(xyz.outputs['Z'],ramp.inputs[0])
    tree.links.new(ramp.outputs[0],tree.nodes.get("Principled BSDF").inputs['Emission Color'])
    box(0,20,3.98,15,.1,15.7,("1e254e",1))
    for i in range(221):
        x,z=uniform(-6.3,6.3),uniform(.8,11.4)
        r=uniform(.007,.027)
        color=pick([("c1cfff",1.3),("ffdc9d",2.4),("deeaff",1.8)])
        ball(x,18,z,r,.02,r,color)
        if i%20 == 5:
            ball(x,18,z,r*.44,.02,r*4.3,color)
            ball(x,18,z,r*3.1,.02,r*.44,color)
    ball(1.76 if city == "berlin" else 3.41,16,5.8,1.02,1.02,1.02,("ffde86",3.15))
    # Layered silhouettes of hills and distant blocks.
    for i in range(9):
        ball(uniform(-6,6),12, -1.6,uniform(1,3.7),1,uniform(1.65,3.8),(skyline,.38))
    for layer in range(3):
        x=-7
        while x<7:
            w=uniform(.45,1.28)
            y=9.6-layer*2.35
            h=uniform(1.11,4.4-layer*.4)
            color=pick([("443773",.87),("594282",.88)]) if not layer else pick(["3b457c","252951","232d62","383c7e"])
            box(x,y,h*.5,w,.56,h,color)
            box(x,y,h,w*1.04,.59,.071,roof)
            if rng.random()<.48:
                box(x-.1,y,h+.12,w*.42,.47,.242,color)
            for k in range(int(h/.317)):
                for j in (-1,0,1):
                    if rng.random()<.46:
                        box(x+j*w*.289,y-.286,.176+.302*k,w*.105,.028,.143,pick([amber,twilight,peach]))
            x+=w+.035
    # Water with a rippled normal field. Real geometry reflects in the river.
    mat=material("162556")
    tree=mat.node_tree
    nodes=tree.nodes
    water=nodes.get("Principled BSDF")
    water.inputs["Roughness"].default_value=.18
    water.inputs["Metallic"].default_value=.52
    separate=nodes.new("ShaderNodeTexCoord")
    mapping=nodes.new("ShaderNodeVectorMath")
    mapping.operation="MULTIPLY"
    mapping.inputs[1].default_value=(31,490,1)
    noise=nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value=1
    noise.inputs['Detail'].default_value=2.3
    bump=nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value=.41
    bump.inputs['Distance'].default_value=.047
    tree.links.new(separate.outputs['Generated'],mapping.inputs[0])
    tree.links.new(mapping.outputs[0],noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"],water.inputs["Normal"])
    box(0,-27,-.12,19,83,.2,"162556")
    box(0,2,.232,15,4,.65,dark)
    box(0,1,.54,15,2.38,.13,stone)
    for i in range(44):
        x=i*.302-6.43
        box(x,-.027,.294,.13,.052,.28,roof)
        if i%2==0:
            ball(x,-.105,.671,.061,.061,.083,lit)
    for i in range(27):
        x=i*.49-6.2
        r=uniform(.32,.68)
        ball(x,1.36,.989,r,r,r,pick([roof,"214774","19616a"]))
    # Pools of lantern light and a railing on the near bank.
    for side in (-1,1):
        for j in range(3):
            x,y=side*(4.88+j*.76),-6-j*1.37
            post(x,y,1.55,.059,3.1,dark)
            post(x,y,2.921,.188,.115,bronze)
            box(x,y,3.244,.263,.263,.559,lit,.33)
            peak(x,y,3.673,.328,.277,dark)
            ball(x,y,3.84,.063,.063,.107,amber)
            for a in [-1,1]:
                post(x+.139*a,y-.132,3.239,.017,.595,dark)
        ball(5.83*side,-6,.245,1.49,1.52,1.88,dark)
        for i in range(16):
            ball(uniform(5,6.55)*side,-5.7,uniform(.8,2.71),.37,.38,.53,pick([dark,"172740","244963"]))


def tower(x,y,h,w=1.38,face=None,steeple=True):
    box(x,y,h*.5,w,1.02,h,face or wall)
    box(x,y,h-.05,w*1.16,1.17,.142,bronze)
    box(x,y,h-.287,w*1.061,1.13,.098,amber)
    for dx in [-.421,.421]:
        box(x+dx*w,y-.52,h*.5,.087,.119,h,stone)
    lights(x,y-.525,1.22,3,max(1,int((h-1.6)/.73)),w*.216,.729,w*.113,.371)
    if steeple:
        peak(x,y,h+w*.73,w*.723,w*1.51,roof)
        post(x,y,h+w*1.48,.025,.5,bronze)
        ball(x,y,h+w*1.56,.081,.081,.118,lit)


def arch(x,y,z,r,h,color):
    for d in (-1,1):
        post(x+d*r,y,z+h*.5,.083,h,color)
        box(x+d*r,y,z+h,.242,.22,.123,stone)
    for i in range(13):
        a,b=i*pi/13,(i+1)*pi/13
        line((x+r*cos(a),y,z+h+r*sin(a)),(x+r*cos(b),y,z+h+r*sin(b)),.088,color)


def hall(x,z,w,h,face=None):
    box(x,1.31,z+.5*h,w,1.56,h,face or wall)
    for k in (0,.12):
        box(x,1.318,z+h+k,w+.143,1.83,.08,bronze if k else stone)
    n=int(w/.61)
    lights(x,.499,z+h*.537,n,1,.58,.5,.259,min(.698,h*.55),amber)
    for i in range(n+1):
        post(x+(i-n/2)*.58,.432,z+.512*h,.082,h,stone)


def dome(x,z,r,color):
    post(x,1.35,z+.26*r,r,.521*r,stone)
    for i in range(9):
        a=i*pi/8
        post(x+cos(a)*r,1.35-sin(a)*r,z+.26*r,.062,.5*r,amber)
    ball(x,1.35,z+.492*r,r*1.05,r*1.05,r*1.009,color)
    for i in range(7):
        a=i*pi/6
        line((x+cos(a)*r,1.35-sin(a)*r,z+.62*r),(x,1.35,z+1.5*r),.046,bronze)
    post(x,1.35,z+1.58*r,r*.15,.35*r,bronze)
    ball(x,1.35,z+1.82*r,.09,.09,.119,lit)


def pagoda(x,tiers,w,col):
    z=.91
    for level in range(tiers):
        width=w*(1-.092*level)
        box(x,1.441,z+.506,width*.743,1.878,1.087,col)
        lights(x,.479,z+.52,max(2,int(width*1.11)),1,.482,.48,.289,.617,amber)
        for side in (-1,1):
            box(x+side*width*.343,.38,z+.555,.082,.173,1.11,bronze)
            ball(x+side*width*.406,.371,z+.587,.11,.11,.163,peach)
        box(x,1.432,z+1.041,width,2.313,.156,roof)
        box(x,1.442,z+.969,width+.051,2.306,.066,amber)
        for k in range(4):
            box(x,1.444,z+1.143+k*.082,width*(1-.134*k),2.23-.29*k,.083,roof)
        for d in [-1,1]:
            line((x+width*.366*d,.293,z+1.041),(x+width*.548*d,.249,z+1.285),.091,roof)
            ball(x+width*.548*d,.25,z+1.363,.062,.062,.093,lit)
        z+=1.36
    post(x,1.428,z+.28,.048,.722,bronze)
    ball(x,1.428,z+.636,.103,.103,.177,lit)


def landmark(key):
    x=-2.42
    if key=='paris':
        for y in (.63,1.94):
            for d in [-1,1]:
                def foot(i):
                    return (x+d*(.042+2.375*(1-i/12)**1.92),y, .567+i*.664)
                for i in range(12):
                    line(foot(i),foot(i+1),.115 if i<4 else .076,bronze)
                    ball(*foot(i),.064,.066,.059,lit)
                    q,z=foot(i)[0],foot(i)[2]
                    u=foot(i+1)[0]
                    if i<6:
                        line((q-d*.417,y,z),(u,y,z+.665),.034,amber)
                        line((q,y,z),(u-d*.38,y,z+.665),.034,bronze)
                        line((q-d*.417,y,z),(u-d*.38,y,z+.665),.069,bronze)
                for i in range(4,11):
                    line(foot(i), (2*x-foot(i+1)[0],y,foot(i+1)[2]),.033,amber)
        arch(x,.622,.565,1.68,.741,bronze)
        for z,w in [(3.106,3.51),(4.532,2.075),(8.123,.721)]:
            box(x,1.236,z,w,1.669,.298,bronze)
            box(x,1.236,z+.049,w+.12,1.69,.062,lit)
        post(x,1.252,8.712,.034,1.05,bronze)
        ball(x,1.241,9.25,.071,.071,.076,lit)
    elif key in ('beijing','hangzhou','xian'):
        count, w = {'beijing':(3,5.393),'hangzhou':(5,3.475),'xian':(2,4.818)}[key]
        hall(-1.43,.58,7.263,1.457,"a33131")
        if key=='xian':
            for dx in (-2.32,2.32):
                tower(-1.43+dx,1.43,3.24,.829,"bd4c39",False)
        pagoda(-1.84,count,w,"aa3033")
    elif key=='berlin':
        for i in range(6):
            pos=-4.5+i*1.151
            post(pos,.791,2.331,.222,3.491,stone)
            for z in [1.01,3.928]:
                box(pos,.791,z,.605,.72,.24,bronze)
            line((pos-.157,.616,1.081),(pos-.157,.616,3.923),.025,amber)
        for i in range(3):
            box(-1.616,1.198,4.19+i*.255,6.72+i*.196,1.477,.245,stone if i!=1 else wall)
            box(-1.616,.417,4.256+i*.255,6.869,.118,.053,amber)
        box(-1.616,1.19,5.151,2.69,1.36,.594,wall)
        for j in range(4):
            u=-2.639+j*.658
            ball(u,1.1,5.899,.272,.479,.445,roof)
            ball(u,.781,6.364,.152,.27,.25,roof)
            for d in (-1,1):
                line((u+.143*d,.91,5.812),(u+.176*d,.798,5.41),.056,roof)
        post(-1.654,1,6.223,.047,1.548,bronze)
        ball(-1.654,1,7.026,.321,.023,.278,bronze)
        post(3.357,2.72,3.711,.113,7.31,stone)
        ball(3.357,2.72,6.244,.612,.612,.538,roof)
        post(3.357,2.72,6.374,.628,.095,lit)
        peak(3.357,2.72,7.65,.084,2.01,peach)
    elif key=='rome':
        for j in range(3):
            count=9-j*2
            for i in range(count):
                pos=-4.756+i*.838
                y=.407+(i-4)**2*.069
                box(pos,y+.225,1.596+1.626*j,.889,.258,1.854,wall)
                box(pos,y+.048,1.435+1.626*j,.677,.082,1.18,dark)
                arch(pos,y-.041,.862+1.626*j,.367,.853,stone)
                box(pos,y-.052,2.211+1.626*j,.925,.365,.202,stone)
                box(pos,y-.143,2.294+1.626*j,.933,.244,.068,amber)
    elif key in ('shanghai','chengdu'):
        for d in (-1,0,1):
            line((x+d*1.666,1,.565),(x+d*.239,1,3.212),.151,stone)
            post(x+d*.278,1,3.912,.124,5.944,stone)
        for z,r in ([(3.2,1.158),(6.912,.745)] if key=='shanghai' else [(6.508,1.42)]):
            ball(x,1,z,r,r,r*(1 if key=='shanghai' else .496),"ba457f" if key=='shanghai' else bronze)
            post(x,1,z,r*1.049,.141,lit)
            post(x,1,z+.229,r,.073,peach)
        peak(x,1,7.908,.126,3,stone)
        ball(x,1,9.25,.066,.066,.116,lit)
        tower(.216,2.01,5.354,1.168,"34548a",False)
    elif key in ('brussels','montreal'):
        if key=='brussels':
            points=[(x,1,7.45), (x,1,4.878), (x,1,2.22)]
            for d in (-1,1):
                points.extend([(x+1.797*d,1,6.113),(x+2.014*d,1,3.537),(x+1.191*d,1,1.176)])
            for v in points:
                ball(*v,.487,.487,.487,"899bcb")
                ball(v[0]-.135,v[1]-.461,v[2]+.139,.091,.031,.072,lit)
                for u in points:
                    if 0<(Vector(u)-Vector(v)).length<2.77 and u<v:
                        line(u,v,.077,stone)
                if v[2]<3.9:
                    line(v,(v[0]*1.17,1,.544),.11,roof)
        else:
            center=Vector((x,1,3.411))
            r=2.531
            ball(*center,r,r,r,"3666a6")
            def vertex(u,v):
                return center+Vector((r*cos(u)*cos(v),r*sin(u)*cos(v),r*sin(v)))
            for i in range(14):
                z=(i/14-.5)*pi
                for j in range(14,28):
                    a=j/14*pi
                    v=vertex(a,z)
                    for to in [vertex(a+pi/14,z),vertex(a,z+pi/14),vertex(a+pi/14,z+pi/14)]:
                        line(v,to,.023,twilight)
    elif key=='sydney':
        for j,d in enumerate((-1,-1,1,1)):
            u=-4.04+j*1.41
            shell=ball(u,1.16,2.303,.841,.846,2.573 if j==1 else 2.094,stone)
            shell.rotation_euler.y=d*(.441+.122*j)
            for a in [-.27,0,.27]:
                line((u-d*.618,.399,1.114),(u+d*(1.145+a),.462,3.857-abs(a)),.03,amber)
        hall(-1.927,.619,7.118,1.143)
    elif key=='barcelona':
        hall(-2.056,.59,4.628,3.456)
        for i,h in enumerate([5.79,7.41,7.84,6.162]):
            u=-4.013+i*1.214
            peak(u,1.014,h*.511,.781,h,wall)
            ball(u,1.014,h,.187,.178,.225,amber)
            for j in range(5):
                box(u,.586+.078*j,3.45+j*.476,.098,.253,.309,lit)
        arch(-2.102,.394,.596,.836,1.779,bronze)
    elif key=='buenosaires':
        peak(x,1.192,4.427,.692,8.174,stone)
        for h,w in [(1.13,1.449),(3.113,.978),(5.542,.617)]:
            box(x,1.201,h,w,w,2.521,stone)
        box(x,.88,6.454,.157,.089,.37,roof)
        for u in (-4.2,-.373):
            tower(u,2.269,3.77,1.058,"cc7c6d",False)
    elif key in ('london','venice','seville'):
        u=-3.174
        if key=='venice':
            for i in range(6):
                arch(-1.87+i*.974,.488,.729,.434,1.3,stone)
            dome(.479,2.513,1.123,roof)
        else:
            hall(-.893,.595,4.821,1.78)
            if key=='seville':
                dome(-.739,2.47,1.232,bronze)
        tower(u,1.65,6.742,1.585,wall)
        if key=='london':
            box(u,1.081,5.678,1.423,.162,1.414,bronze)
            ball(u,.979,5.684,.62,.074,.62,lit)
            for j in range(12):
                a=j*pi/6
                ball(u+.501*sin(a),.894,5.684+.501*cos(a),.042,.016,.047,dark)
            line((u,.868,5.684),(u+.365,.865,5.931),.043,dark)
            line((u,.868,5.684),(u-.231,.864,5.983),.044,dark)
    elif key in ('newyork','world','streets','hamburg'):
        heights = {'newyork':[3.66,6.282,4.127,3.1,4.614,3.28], 'world':[4.441,3.05,4.278,5.211,3.28,4.525],
                   'streets':[4.202,3.241,4.021,3.449,5.035,4.028], 'hamburg':[3.002,3.51,3.722,3.997,4.802,5.628]}
        for i,h in enumerate(heights[key]):
            u=-4.331+i*1.672
            tower(u,1.55,h,1.494, pick(["4d4d8c","3d3976",wall]),key=='streets')
            if key=='newyork' and i==1:
                for j in range(4):
                    box(u,1.565,h+.319*j,1.37-.275*j,.912,.382,bronze)
                peak(u,1.596,h+1.726,.161,1.628,lit)
    elif key in ('edinburgh','salzburg'):
        ball(-1.221,1.459,1.025,4.169,1.948,1.89,"393962")
        for i,h in enumerate([4.756,4.164,5.697,4.329,4.354]):
            u=-3.812+i*1.237
            tower(u,1.52,h,1.27,stone if key=='salzburg' else wall, i in [0,2,4])
            for d in (-1,1):
                box(u+.467*d,1.42,h+.142,.245,.853,.405,stone)
    else:
        height=4.177 if key=='mexico' else 3.337
        hall(-1.58,.578,6.187,height-.613)
        if key in ('munich','lyon','vienna'):
            for d in [-1,1]:
                u=-1.98+1.892*d
                tower(u,1.32,5.749 if key!='vienna' else 4.637,1.024,wall,key!='munich')
                if key=='munich':
                    dome(u,5.744,.702,roof)
        if key!='munich':
            dome(-1.981,height,1.662 if key=='mexico' else 1.281,
                 {"madrid":"b34468","nice":"f07682","mexico":bronze}.get(key,roof))
        if key=='nice':
            for u in [-4.33,1.48]:
                post(u,.004,2.371,.09,3.978,bronze)
                for i in range(6):
                    a=i*pi/3
                    ob=ball(u+.627*sin(a),.104+.619*cos(a),4.47,.224,.716,.181,roof)
                    ob.rotation_euler.z=-a
    # Warm lamps along the quay.
    for i in range(12):
        u=-5.511+i*1.017
        post(u,-.108,1.038,.023,.928,dark)
        ball(u,-.108,1.539,.068,.068,.11,lit)


for city in selection or cities:
    rng=random.Random(city)
    uniform,pick=rng.uniform,rng.choice
    dark,bronze,stone='111337','dd853a','ffca85'
    roof=pick(['2a5875','193860','265464','433476'])
    wall=pick(['e79655','cb6468','c56f64','d6907b'])
    lit,amber,peach,twilight=('ffd17e',5.7),('ffbf55',1.97),('ff754c',1.84),('9fc7ff',1.42)
    skyline,sunset=pick([("ff9c6a","8854be"),("ff8c95","884198"),("ef8c94","6743ae"),("ffa656","6856bd")])
    stage()
    sky()
    landmark(city)
    s.render.filepath=str(folder / (city + ".png"))
    b.ops.render.render(write_still=True)
