"""原创叶簇图集母版。只在 Blender 中给四个弯枝长叶，用正交透明实渲生成裁切图。"""
from pathlib import Path
import sys,bpy,random,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
from mathutils import Vector as V
name=sys.argv[-1]
file=SRC/(name+'.blend')
dst=EV/(name+'.png')
if bpy.data.filepath or not bpy.app.background or file.exists() or dst.exists():raise RuntimeError('仅能创建新试片')
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
def mat(key,h):
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    c=tuple(lin(h))+(1,)
    b.inputs['Base Color'].default_value=c
    b.inputs['Emission Color'].default_value=c
    b.inputs['Emission Strength'].default_value=1
    b.inputs['Roughness'].default_value=.82
    m.diffuse_color=c
    return m
def ribbon(p,q,width,slot):
    side=(q-p).cross(V((0,1,0))).normalized()
    k=len(vs)
    vs.extend([p-side*width,p+side*width,q+side*width*.51,q-side*width*.51])
    fs.append((k,k+1,k+2,k+3))
    ids.append(slot)
def blade(p,u,l,r,slot):
    u=u.normalized()
    side=u.cross(V((0,-1,0))).normalized()
    k=len(vs)
    for t,w in ((0,.018),(.29,.89),(.5,1),(.79,.64),(1,.012)):
        x=p+u*l*t+V((0,-.021*t*t,-.037*t*t))
        vs.extend([x-side*r*w,x+V((.001,-.008*w,0)),x+side*r*w])
    for j in range(4):
        a=k+j*3
        fs.extend([(a,a+3,a+4,a+1),(a+1,a+4,a+5,a+2)])
        ids.extend([slot,slot+1])
    ribbon(p,p+u*l*.72+V((0,-.016,-.018)),.00135,slot+1)
colors=['59462B','3D612F','517639','628434','8F9E45','759037','A7B34E','2C5738','5B7941','789234','9EAB4D','607630','96A94F']
mats=[mat('Leaf_%02d'%i,c) for i,c in enumerate(colors)]
for i in range(4):
    vs=[];fs=[];ids=[]
    rng=random.Random(781+i)
    start=V((i%2+.5,0,i//2+.042))
    axis=V((rng.uniform(-.077,.063),-.033,.83))
    def main(t):return start+t*axis+V((.054*sin(4*t+i)*t,0,0))
    for j in range(10):ribbon(main(j*.1),main((j+1)*.1),.012-.0009*j,0)
    for j in range(11):
        t=.10+j*.071
        sign=-1 if (i+j)%2 else 1
        length=(.198+.122*sin(pi*t))*(1.36-.86*t)
        q=main(t)
        end=q+V((sign*length,rng.uniform(-.06,.011),.098+rng.uniform(.01,.058)))
        ribbon(q,end,.006,0)
        for a in range(6):
            p=q.lerp(end,(a+.1)/6)
            u=V((sign*rng.uniform(.25,.99),rng.uniform(-.43,.39),(-.19 if a%2 else .69)+rng.uniform(-.4,.43)))
            size=rng.uniform(.119,.209)*(1.18-.31*t)
            slot=rng.choice([1,1,3,5,7,9,11] if j<6 else [1,3,5,5,9,11])
            blade(p,u,size,rng.uniform(.026,.047),slot)
    for j in range(5):
        p=main(.855+.019*j)
        blade(p,V((sin(j*1.31),-.20,1)),.137,.028,5)
    # 保留每格边缘的透明留白。实际卡片坐标也使用该内缩边界。
    for p in vs:
        p.x=min(i%2+.966,max(i%2+.034,p.x))
        p.z=min(i//2+.966,max(i//2+.034,p.z))
    mesh=bpy.data.meshes.new('Sprig_%02d'%i)
    mesh.from_pydata(vs,[],fs)
    mesh.update()
    for m in mats:mesh.materials.append(m)
    for poly,slot in zip(mesh.polygons,ids):poly.material_index=slot
    ob=bpy.data.objects.new(mesh.name,mesh)
    s.collection.objects.link(ob)
d=bpy.data.cameras.new('Bake')
d.type='ORTHO'
d.ortho_scale=2
cam=bpy.data.objects.new('Cam_Bake',d)
s.collection.objects.link(cam)
cam.location=(1,-4,1)
cam.rotation_euler=(pi/2,0,0)
s.camera=cam
s.render.engine='CYCLES'
s.render.threads_mode='FIXED'
s.render.threads=3
s.cycles.samples=8
s.cycles.max_bounces=0
s.cycles.use_denoising=False
s.render.film_transparent=True
s.view_settings.view_transform='Standard'
s.render.resolution_percentage=100
s.render.resolution_x=s.render.resolution_y=1024
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGBA'
s.render.filepath='//Sprigs.png'
bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
s.render.filepath=str(dst)
bpy.ops.render.render(write_still=True)