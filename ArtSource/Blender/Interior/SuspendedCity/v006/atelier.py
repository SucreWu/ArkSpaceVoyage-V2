"""第 3 段装配。只复用 v004 的街道参数与 v005 经核验的开放档口，绝不加载操作中的文件。"""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.extend([str(HERE.parent/ver) for ver in ('v005','v004')])
from form import *
DIR=HERE
OUT=ROOT/'Saved/Cabin/SuspendedCity'/DIR.name
DER=ROOT/'ArtSource/Derived/Interior/SuspendedCity'/DIR.name
CFG=json.loads((DIR/'input.json').read_text('utf8'))
V=Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
def look(name,eye,to,lens=50,ortho=0):
    group('Inspection')
    d=bpy.data.cameras.new(name)
    d.sensor_fit='HORIZONTAL'
    d.sensor_width=36
    d.clip_start=.008
    d.clip_end=480
    d.display_size=.18
    d.passepartout_alpha=1
    o=obj('Cam_'+name,d)
    o.location=eye
    o.rotation_euler=(V(to)-V(eye)).to_track_quat('-Z','Y').to_euler()
    o.data.lens=lens
    if ortho:d.type='ORTHO';d.ortho_scale=ortho
    return o

def mark(shot):
    S.camera=bpy.data.objects['Cam_'+shot]
    for sc in bpy.data.screens:
        for a in sc.areas:
            if a.type!='VIEW_3D':continue
            sp=a.spaces.active
            sp.shading.type='SOLID'
            sp.shading.light='STUDIO'
            sp.shading.studio_light='paint.sl'
            sp.shading.color_type='MATERIAL'
            sp.shading.show_cavity=True
            sp.shading.cavity_type='BOTH'
            sp.shading.show_object_outline=False
            sp.clip_end=460
            sp.clip_start=.02
            sp.overlay.show_overlays=False
            sp.region_3d.view_perspective='CAMERA'
            sp.region_3d.view_camera_zoom=14
            sp.camera=S.camera
            sp.show_gizmo=False

def light(name,p,t,w,sz,col=(1,.91,.81),r=0,typ='AREA'):
    d=bpy.data.lights.new(name,typ)
    d.energy=w
    d.color=col
    if typ=='SUN':d.angle=radians(sz)
    else:
        d.size=sz
        if r:d.shape='RECTANGLE';d.size_y=r
    o=obj(name,d)
    o.location=p
    o.rotation_euler=(V(t)-V(p)).to_track_quat('-Z','Y').to_euler()
    return o

def kiosk():
    import body,shutter,display,brew,pantry
    body.build()
    shutter.build()
    brew.build()
    display.build()
    pantry.build()
    S.frame_set(1)
    # 经营时保持卷帘全开。检修门和出餐卷筒的动作另见 v005 样机。
    for o in tuple(S.objects):
        if o.animation_data and o.animation_data.action:
            o.animation_data.action.use_fake_user=True
            for curve in o.animation_data.action.fcurves:curve.mute=True

def sweep(name,points,radii,mat,n=10,flat=1,axis=None):
    """以沿线运输的截面避免弯头扭结。"""
    pts=list(map(V,points))
    rings=[]
    for j,p in enumerate(pts):
        a=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        if j==0:u=V(axis) if axis is not None else a.orthogonal()
        u=(u-a*u.dot(a)).normalized()
        v=a.cross(u).normalized()
        r=radii[j] if isinstance(radii,(list,tuple)) else radii
        rings.append([p+r*(u*cos(tau*i/n)+flat*v*sin(tau*i/n)) for i in range(n)])
    return loft(name,rings,mat,0,True)

def subdiv(o,lvl=1):
    mod=o.modifiers.new('Contour','SUBSURF')
    mod.levels=lvl
    mod.render_levels=lvl
    return o
def mesh_groups(groups):
    return [o for g in groups if g in bpy.data.collections for o in bpy.data.collections[g].objects if o.type in ('MESH','CURVE')]

def studio(label):
    import stage
    stage.init()
    S.name=label

def save(target,view,frame):
    S.frame_start=1
    S.frame_end=288
    S.render.fps=24
    S.frame_set(frame)
    S.render.filepath='//SC_View.png'
    mark(view)
    bpy.context.view_layer.update()
    print('独立装配',len(bpy.data.objects),'件，机位',view,flush=True)
    if target.exists():raise FileExistsError(target)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)