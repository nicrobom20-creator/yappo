"""Blender 4.3. Render the refractive heart used inside Yappo's WebGL instrument.
blender -b --python-exit-code 1 -P crystal.py -- /path/to/core.png
"""
import sys
import bpy as b
from math import sin,cos,pi
from mathutils import Vector

b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=68
s.cycles.use_denoising=False
s.cycles.max_bounces=10
s.cycles.transparent_max_bounces=10
s.render.film_transparent=True
s.render.resolution_x=s.render.resolution_y=720
s.render.resolution_percentage=100
s.render.filepath=sys.argv[-1]
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - High Contrast'
s.world=b.data.worlds.new("Indigo")
s.world.color=(.035,.016,.081)
b.ops.object.camera_add(location=(0,0,6))
s.camera=b.context.object
s.camera.data.type='ORTHO'
s.camera.data.ortho_scale=2.53

def material(name,color,metallic,refraction,roughness,glow=0):
    m=b.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metallic
    p.inputs['Transmission Weight'].default_value=refraction
    p.inputs['Roughness'].default_value=roughness
    p.inputs['IOR'].default_value=1.48
    p.inputs['Emission Color'].default_value=(*color,1)
    p.inputs['Emission Strength'].default_value=glow
    return m

water=material("Optical glass",(.77,.85,1),.09,.98,.043)
silver=material("Platinum",(.77,.87,1),.94,0,.068)
purple=material("Violet",(.37,.2,1),.54,.35,.08)
aqua=material("Light",(.11,.98,.74),.22,.19,.15,3.8)
b.ops.mesh.primitive_ico_sphere_add(subdivisions=5,radius=.83)
core=b.context.object
for v in core.data.vertices:
    x,y,z=v.co
    v.co*=1+.113*sin(10*x-6*y)*sin(9*z+4*x)+.052*cos(17*x+12*y)*sin(15*z)
for face in core.data.polygons: face.use_smooth=True
core.data.materials.append(water)
for k in range(4):
    b.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.53-k*.077)
    ob=b.context.object
    ob.data.materials.append([water,silver,water,aqua][k])
    ob.rotation_euler=(k*1.6,k*.43,k*2.7)
    if k==1:
        ob.modifiers.new("Lattice","WIREFRAME").thickness=.036
for i in range(6):
    curve=b.data.curves.new('Ribbon','CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=[.093,.052,.025,.013,.028,.022][i]
    curve.bevel_resolution=4
    path=curve.splines.new('POLY')
    path.points.add(575)
    path.use_cyclic_u=True
    for j,p in enumerate(path.points):
        t=2*pi*j/576
        u=(5+i%2)*t
        v=(7+i*2)*t
        r=.76+.24*cos(v)
        p.co=(r*cos(u),r*sin(u),.4*sin(v),1)
    ob=b.data.objects.new('Ribbon',curve)
    s.collection.objects.link(ob)
    curve.materials.append([water,silver,purple,silver,water,silver][i])
    ob.rotation_euler=(.3+i*.55,i*.78,i*1.57)
for i,color in enumerate([(.1,.77,1),(.38,.09,1),(1,.33,.14),(.21,.98,.56),(.83,.93,1),(.2,.25,1),(.99,.1,.48),(.27,.94,1),(.74,.49,1)]):
    a=2*pi*i/9
    b.ops.object.light_add(type='AREA',location=(2.6*cos(a),2.6*sin(a),1.85 if i%2 else -1.6))
    ob=b.context.object
    ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    ob.data.energy=215
    ob.data.shape='RECTANGLE'
    ob.data.size=2.7
    ob.data.size_y=.18 if i%2 else .66
    ob.data.color=color
b.ops.render.render(write_still=True)
