"""第 2 段白模的米制构件与校准工具。只供空场景脚本使用。"""
import bpy, bmesh, math, json, sys
from mathutils import Vector, Matrix
from pathlib import Path
DIR=Path(__file__).resolve().parent
ROOT=DIR.parents[4]
OUT=ROOT/'Saved'/'Cabin'/'SuspendedCity'/DIR.name
DATA=ROOT/'ArtSource'/'Derived'/'Interior'/'SuspendedCity'/DIR.name
CFG=json.loads((DIR/'input.json').read_text('utf8'))
S=bpy.context.scene
PAL={'shell':(.74,.70,.59),'dark':(.072,.114,.14),'sea':(.028,.216,.25),'warm':(.92,.434,.122)}
MATS={}
ACTIVE=None

def group(label):
    global ACTIVE
    ACTIVE=bpy.data.collections.get(label)
    if not ACTIVE:
        ACTIVE=bpy.data.collections.new(label)
        S.collection.children.link(ACTIVE)
    return ACTIVE

def material(key,rgb):
    m=bpy.data.materials.new('SC_'+key)
    m.use_nodes=True
    m.diffuse_color=(*rgb,1)
    p=next(t for t in m.node_tree.nodes if t.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=.84
    if 'Specular IOR Level' in p.inputs:p.inputs['Specular IOR Level'].default_value=.24
    MATS[key]=m
    return m

def obj(name,data=None):
    o=bpy.data.objects.new(name,data)
    ACTIVE.objects.link(o)
    return o

def mesh(name,verts,faces,mat='shell',bev=0.0,role='solid',smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    bm.to_mesh(data)
    bm.free()
    if smooth:
        for f in data.polygons:f.use_smooth=True
    o=obj(name,data)
    data.materials.append(MATS[mat])
    o['role']=role
    if bev>0:
        b=o.modifiers.new('Edge','BEVEL')
        b.width=bev
        b.segments=2
        b.harden_normals=True
    return o

def box(name,lo,hi,mat='shell',bev=0.0,role='solid'):
    x,y,z=lo
    a,b,c=hi
    v=[(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)]
    return mesh(name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat,bev,role)

def loft(name,a,b,mat='shell',bev=0.,role='solid'):
    n=len(a)
    return mesh(name,list(a)+list(b),[tuple(range(n)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],mat,bev,role)

def slab(name,xy,z1,z2,mat='shell',bev=0.,role='solid'):
    return loft(name,[(x,y,z1) for x,y in xy],[(x,y,z2) for x,y in xy],mat,bev,role)

def rib(name,xz,y1,y2,mat='shell',bev=0.,role='solid'):
    return loft(name,[(x,y1,z) for x,z in xz],[(x,y2,z) for x,z in xz],mat,bev,role)

def beam(name,a,b,r,mat='dark',role='solid',sides=10):
    z=(Vector(b)-Vector(a)).normalized()
    u=z.orthogonal().normalized()*r
    v=z.cross(u)
    ring=[u*math.cos(math.tau*i/sides)+v*math.sin(math.tau*i/sides) for i in range(sides)]
    return loft(name,[Vector(a)+d for d in ring],[Vector(b)+d for d in ring],mat,0,role)

def ball(name,center,scale,mat='shell',role='solid'):
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
    bm.verts.ensure_lookup_table()
    vs=[tuple(center[i]+v.co[i]*scale[i] for i in range(3)) for v in bm.verts]
    fs=[tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return mesh(name,vs,fs,mat,0,role,True)

def cam(label,eye,yaw,pitch):
    data=bpy.data.cameras.new(label)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.lens=18/math.tan(math.radians(44))
    data.clip_start=.035
    data.clip_end=450
    data.display_size=.28
    data.passepartout_alpha=1
    o=obj(label,data)
    o.location=eye
    o.rotation_euler=(math.radians(90+pitch),0,-math.radians(yaw))
    return o

def init():
    S.name='D07_SC_Whitebox'
    S.unit_settings.system='METRIC'
    S.unit_settings.scale_length=1
    for k,v in PAL.items():material(k,v)
    material('grey',(.60,.60,.60))
    group('01_Cameras')
    for a in CFG['对照机位']+CFG['补看机位']:
        o=cam('Cam_'+a['id'],a['eye'],a['yaw'],a['pitch'])
        o['foot']=a['foot']
        o['yaw']=a['yaw']
        o['pitch']=a['pitch']
        o['label']=a['title']
    S.camera=bpy.data.objects['Cam_B']
    g=group('00_Check')
    g.hide_render=True
    g.hide_viewport=True
    box('Meter',(0,0,0),(1,1,1),'shell',0,'ignore')
    box('Axis_X',(0,-.1,-.1),(2,0,0),'warm',0,'ignore')
    box('Axis_Y',(-.1,0,-.1),(0,3,0),'sea',0,'ignore')
    box('Axis_Z',(-.1,-.1,0),(0,0,1.75),'dark',0,'ignore')
    for c in CFG['对照机位']:
        p=obj('Foot_'+c['id'])
        p.location=c['foot']
        p.empty_display_size=.26
    box('Ruler_175',(-13.49,16.296,0),(-13.47,16.316,1.75),'warm',0,'ignore')
