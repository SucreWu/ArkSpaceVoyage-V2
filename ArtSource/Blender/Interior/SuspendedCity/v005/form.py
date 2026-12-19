"""早餐亭母版基本截面、曲线和材质。顶点使用世界米制坐标。"""
import bpy, bmesh, math, json, sys
from mathutils import Vector, Matrix
from pathlib import Path
from math import cos,sin,pi,tau,radians
DIR=Path(__file__).resolve().parent
ROOT=DIR.parents[4]
OUT=ROOT/'Saved/Cabin/SuspendedCity'/DIR.name
DER=ROOT/'ArtSource/Derived/Interior/SuspendedCity'/DIR.name
CFG=json.loads((DIR/'input.json').read_text('utf8'))
S=bpy.context.scene
M={}
ACTIVE=None
def group(name):
    global ACTIVE
    ACTIVE=bpy.data.collections.get(name)
    if ACTIVE is None:
        ACTIVE=bpy.data.collections.new(name)
        S.collection.children.link(ACTIVE)
    return ACTIVE

def obj(name,d):
    o=bpy.data.objects.new(name,d)
    ACTIVE.objects.link(o)
    return o

def material(k,rgb,rough=.38,metal=0):
    m=bpy.data.materials.new('SC_'+k)
    m.use_nodes=True
    m.diffuse_color=(*rgb,1)
    m.metallic=metal
    m.roughness=rough
    p=next(t for t in m.node_tree.nodes if t.type=='BSDF_PRINCIPLED')
    for key,val in [('Base Color',m.diffuse_color),('Roughness',rough),('Metallic',metal)]:
        p.inputs[key].default_value=val
    M[k]=m
    return p

def palette():
    for k,c,r,metal in [
        ('porcelain',(.80,.696,.533),.29,.035),('shell',(.60,.50,.38),.36,.08),
        ('graphite',(.076,.094,.101),.34,.54),('ink',(.015,.026,.031),.33,.23),
        ('steel',(.45,.475,.474),.25,.87),('brass',(.65,.32,.115),.29,.79),
        ('rubber',(.017,.023,.025),.61,.01),('oak',(.40,.192,.067),.48,0),
        ('toast',(.83,.369,.081),.4,0),('crust',(.452,.138,.036),.36,0),
        ('cream',(.89,.837,.687),.35,0),('coffee',(.064,.025,.013),.46,0),
        ('sage',(.066,.202,.205),.32,.28),('floor',(.30,.316,.30),.65,0),
        ('paper',(.705,.353,.134),.66,0),('clay',(.53,.52,.49),.68,0),
        ('coat',(.134,.242,.26),.65,0),('linen',(.504,.458,.375),.7,0)]:
        material(k,c,r,metal)
    M['clay'].use_fake_user=True
    p=material('glass',(.89,.974,.978),.028,0)
    p.inputs['Transmission Weight'].default_value=1
    p.inputs['IOR'].default_value=1.46
    M['glass'].diffuse_color=(.49,.72,.78,.21)
    p=material('lit',(1,.72,.39),.36,0)
    p.inputs['Emission Color'].default_value=(1,.712,.385,1)
    p.inputs['Emission Strength'].default_value=4.7

def mesh(name,verts,faces,mat,b=0,smooth=False):
    d=bpy.data.meshes.new(name)
    d.from_pydata(verts,[],faces)
    d.update()
    bm=bmesh.new()
    bm.from_mesh(d)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    bm.to_mesh(d)
    bm.free()
    o=obj(name,d)
    if mat is not None:d.materials.append(M[mat] if isinstance(mat,str) else mat)
    if smooth:
        for f in d.polygons:f.use_smooth=True
    if b>0:
        m=o.modifiers.new('Edge','BEVEL')
        m.width=b
        m.segments=3
        m.limit_method='ANGLE'
        m.angle_limit=radians(30)
        m.harden_normals=True
        w=o.modifiers.new('Normals','WEIGHTED_NORMAL')
        w.keep_sharp=True
        w.weight=45
    return o

def loft(name,rings,mat,b=0,smooth=False):
    n=len(rings[0])
    assert all(len(pts)==n for pts in rings)
    verts=[p for pts in rings for p in pts]
    faces=[tuple(reversed(range(n)))]
    for j in range(len(rings)-1):
        for k in range(n):
            a=j*n+k
            c=j*n+(k+1)%n
            faces.append((a,c,c+n,a+n))
    faces.append(tuple(range(len(verts)-n,len(verts))))
    return mesh(name,verts,faces,mat,b,smooth)

def box(name,a,c,mat,b=0):
    x,y,z=a
    u,v,w=c
    assert x<u and y<v and z<w,(name,a,c)
    return loft(name,[[(x,y,h),(u,y,h),(u,v,h),(x,v,h)] for h in (z,w)],mat,b)

def rod(name,a,c,r,mat,n=32,b=0):
    d=(Vector(c)-Vector(a)).normalized()
    u=d.orthogonal().normalized()*r
    v=d.cross(u)
    ring=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
    o=loft(name,[[Vector(p)+q for q in ring] for p in (a,c)],mat,b)
    for f in o.data.polygons:
        f.use_smooth=len(f.vertices)==4
    return o

def ball(name,center,r,mat,n=24):
    bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=n,v_segments=max(6,n//2),radius=1)
    bm.verts.ensure_lookup_table()
    o=mesh(name,[tuple(center[i]+v.co[i]*r[i] for i in range(3)) for v in bm.verts],
        [tuple(v.index for v in f.verts) for f in bm.faces],mat,0,True)
    bm.free()
    return o

def path(name,points,radius,mat):
    c=bpy.data.curves.new(name,'CURVE')
    c.dimensions='3D'
    c.bevel_depth=radius
    c.bevel_resolution=3
    c.use_fill_caps=True
    s=c.splines.new('POLY')
    s.points.add(len(points)-1)
    for i,p in enumerate(points):s.points[i].co=(*p,1)
    c.materials.append(M[mat] if isinstance(mat,str) else mat)
    return obj(name,c)

def section(name,xz,y0,y1,mat,b=0):
    return loft(name,[[(x,y,z) for x,z in xz] for y in (y0,y1)],mat,b)

def ring(x0,x1,y0,y1,z,r=.04,n=5):
    out=[]
    for i,(x,y) in enumerate([(x1-r,y1-r),(x0+r,y1-r),(x0+r,y0+r),(x1-r,y0+r)]):
        for j in range(n+1):
            a=pi/2*(i+j/n)
            out.append((x+r*cos(a),y+r*sin(a),z))
    return out

def soft(name,x0,x1,y0,y1,z0,z1,r,mat,b=0):
    return loft(name,[ring(x0,x1,y0,y1,z,r) for z in (z0,z1)],mat,b)
