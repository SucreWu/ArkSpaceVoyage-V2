"""用已渲染的第 52 帧逐个核对店员两眼的视线。眼位只在纸面试算中移动，不动机位、脚位或手。"""
from pathlib import Path
import bpy,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
from mathutils import Vector
from mathutils.bvhtree import BVHTree
S=bpy.context.scene
O=bpy.data.objects
V=Vector
def geometry(o,dg):
    o=o.evaluated_get(dg)
    use=o.type!='MESH'
    m=o.to_mesh()if use else o.data
    if not m:return None
    mat=o.matrix_world
    vertices=[mat@v.co for v in m.vertices]
    faces=[tuple(t.vertices) for t in m.polygons]
    if use:o.to_mesh_clear()
    return vertices,faces
def blockers(dg):
    vertices=[];faces=[];names=[]
    for o in S.objects:
        if o.hide_render or o.type not in ('MESH','CURVE','FONT') or o.users_collection[0].name not in KIOSK:continue
        pts,ids=geometry(o,dg)
        start=len(vertices)
        vertices.extend(pts)
        faces.extend([tuple(start+i for i in t) for t in ids])
        names.extend([o.name]*len(ids))
    return BVHTree.FromPolygons(vertices,faces),names
def path(tree,cam,target):
    mesh,names=tree
    pos=cam.copy()
    d=(target-pos).normalized()
    visited=[]
    for _ in range(35):
        p,n,i,dist=mesh.ray_cast(pos,d,(target-pos).length)
        if i is None:break
        name=names[i]
        if not visited or visited[-1][0]!=name:visited.append([name,[round(q,5)for q in p]])
        pos=p+.00005*d
    return visited
def scan():
    assert bpy.app.background and Path(bpy.data.filepath)==PREV and sha(PREV)==SURVEY['SHA256']
    S.frame_set(52)
    dg=bpy.context.evaluated_depsgraph_get()
    eye=[]
    for tag in ('Clerk_Eye','Clerk_Eye.001','Clerk_Profile'):
        v,_=geometry(O[tag],dg)
        eye.append((V(np.min(np.asarray(v),axis=0))+V(np.max(np.asarray(v),axis=0)))*.5)
    tree=blockers(dg)
    evidence=[]
    for k in 'BGDH':
        cam=O['Cam_'+k].location
        sample=[path(tree,cam,v)for v in eye]
        print('眼到柜体',k,[[a[0]for a in t]for t in sample],flush=True)
        evidence.append(dict(机位=k,近眼=sample[0],远眼=sample[1],头心=sample[2]))
    scene=O['Rig_Clerk']
    pelvis=scene.pose.bones['Spine'].head
    neck=scene.pose.bones['Spine'].tail
    direction=V((.91,.414,0)).normalized()
    rows=[]
    for i in range(19):
        q=neck+direction*i*.02
        l=neck-pelvis
        q.z=pelvis.z+math.sqrt(l.length_squared-(q.x-pelvis.x)**2-(q.y-pelvis.y)**2)
        shift=q-neck
        results=[path(tree,O['Cam_G'].location,t+shift)for t in eye]
        row=dict(水平毫米=20*i,等脊柱长度到颈根=list(q),近眼至头心=[[v[0]for v in p]for p in results])
        rows.append(row)
        print(i*20,[len(v)for v in results],round(q.z,3),flush=True)
    info=dict(输入=sha(PREV),方法='只考虑早餐亭固定件、开启状态的移门、袋、设备与面包。由相机光心指向眼球和头部包围盒中心。几何命中不等于透射后的观感。试算只给颈根偏移上界，未当作新姿势。',眼和头心=[list(w)for w in eye],现有=evidence,假设=rows)
    rec(EV/'facescan.json',info)
if __name__=='__main__':scan()
