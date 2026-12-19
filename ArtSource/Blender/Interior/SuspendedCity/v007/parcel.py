"""第 4 段实走逐像素看袋。使用求值后的 Blender 三角面与 BVH，不以袋心的单条射线代替整个纸袋。"""
from pathlib import Path
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import tan,radians
import sys,bpy,numpy as np,json,hashlib,time
SRC=Path(__file__).resolve().parent
EV=SRC.parents[4]/'Saved/Cabin/SuspendedCity'/SRC.name
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_text('utf8'))
def fetch(seq,key,dim,dt):
    dest=np.empty(len(seq)*dim,dt)
    seq.foreach_get(key,dest)
    return dest.reshape(-1,dim)
def bvh(surfaces):
    if not surfaces:return None,[]
    n=0
    vv=[]
    ff=[]
    ids=[]
    for k,v,f in surfaces:
        vv.append(v)
        ff.append(f+n)
        n+=len(v)
        ids.extend([k]*len(f))
    return BVHTree.FromPolygons(np.vstack(vv).tolist(),np.vstack(ff).tolist(),all_triangles=True),ids
def vertices(obj,cam):
    convert=obj.type!='MESH'
    mesh=obj.to_mesh()if convert else obj.data
    if not mesh or not len(mesh.polygons):
        if convert:obj.to_mesh_clear()
        return None
    mesh.calc_loop_triangles()
    mat=np.asarray(cam@obj.matrix_world)
    v=fetch(mesh.vertices,'co',3,np.float32)@mat[:3,:3].T+mat[:3,3]
    f=fetch(mesh.loop_triangles,'vertices',3,np.int32)
    findex=fetch(mesh.loop_triangles,'material_index',1,np.int32)[:,0]
    slots=[m.name.split('.')[0]if m else ''for m in mesh.materials]
    if convert:obj.to_mesh_clear()
    return v,f,findex,slots
def role(obj,group):
    n=obj.name
    if group=='Hands_Clerk'and n.startswith('Pinch_'):return 2
    if group=='Hands_Guest'and n.startswith('Base_'):return 3
    if group=='Hands_Guest'and n.startswith('Side_'):return 4
    if group.endswith('_Guest'):return 5
    if group.endswith('_Clerk'):return 6
    return 7
def hit_frame(scene,expected,w,keep):
    frame=expected['帧']
    scene.frame_set(frame)
    graph=bpy.context.evaluated_depsgraph_get()
    cam=scene.camera.evaluated_get(graph)
    tf=cam.matrix_world
    assert cam.name=='Cam_Route' and abs(cam.data.angle_x-radians(88))<1.e-5
    assert max(abs(tf[i][j]-expected['世界矩阵'][i][j])for i in range(4)for j in range(4))<1.e-6
    assert cam.data.type=='PERSP'and cam.data.shift_x==cam.data.shift_y==0
    assert scene.render.pixel_aspect_x==scene.render.pixel_aspect_y
    inv=tf.inverted()
    h=w*9//16
    k=.5*w/tan(cam.data.angle_x*.5)
    z0=cam.data.clip_start
    bag=[]
    others=[]
    for base in scene.objects:
        if base.type not in ('MESH','FONT','CURVE','SURFACE'):continue
        obj=base.evaluated_get(graph)
        g=base.users_collection[0].name
        if obj.hide_render or not obj.visible_camera or all(c.hide_render for c in base.users_collection):continue
        if g in ('Glow','LightStudy')or base.name.startswith('Shaft_Main'):continue
        if g=='Parcel':
            vv,ff,_,_=vertices(obj,inv)
            bag.append(((1,base.name),vv,ff))
        else:others.append((obj,g,base.name))
    points=np.vstack([v for key,v,f in bag])
    d=-points[:,2]
    initial=expected['袋心首面']
    record=dict(帧=frame,机位=expected['机位'],袋心首面=initial,投影范围=None,单独入画=0,实际可见=0,占比=None,隔玻璃=0,遮挡物=[],行段=[])
    if d.max()<z0:return record
    test=points[d>=z0]
    assert len(test)>0
    xy=test[:,:2]/(-test[:,2:])*[k,-k]+[w/2,h/2]
    x0,y0=np.maximum(0,np.floor(xy.min(axis=0)-1)).astype(int).tolist()
    x1,y1=np.minimum([w,h],np.ceil(xy.max(axis=0)+1)).astype(int).tolist()
    if x0>=x1 or y0>=y1:
        # 若跨越相机近平面，仍须保证所有角点在同一侧画外。
        if d.min()<z0:
            assert (points[:,0]*k>d*w*.5).all()or(points[:,0]*k<-d*w*.5).all()or(abs(points[:,1]*k)>d*h*.5).all()
        return record
    assert d.min()>z0
    record['投影范围']=[x0,y0,x1,y1]
    far=min(cam.data.clip_end,float(d.max()+.001))
    # 只剔除八角全部处在袋体小视锥某一平面外侧的物体。跨面三角形保留进行真实相交检查。
    planes=np.array([[1,0,(x0-w/2)/k],[-1,0,-(x1-w/2)/k],[0,1,(h/2-y1)/k],[0,-1,-(h/2-y0)/k],[0,0,-1],[0,0,1]],np.float64)
    dd=np.array([0,0,0,0,-z0,far])
    # 将平面直接变到局部，用包围盒中心与投影半径做保守判定。
    boxes=np.asarray([[list(v)for v in o.bound_box]for o,g,n in others],np.float64)
    transforms=np.asarray([[list(row)for row in inv@o.matrix_world]for o,g,n in others],np.float64)
    local=planes@transforms[:,:3,:3]
    off=transforms[:,:3,3]@planes.T+dd
    mid=(boxes.min(1)+boxes.max(1))*.5
    half=(boxes.max(1)-boxes.min(1))*.5
    candidates=(np.sum(local*mid[:,None,:]+abs(local)*half[:,None,:],axis=2)+off>=-1.e-4).all(1)
    solid=[]
    glass=[]
    for j in np.flatnonzero(candidates):
        obj,g,name=others[j]
        result=vertices(obj,inv)
        if not result:continue
        v,faces,fidx,slots=result
        side=v@planes.T+dd
        unless=np.zeros(len(faces),bool)
        for a in range(6):unless|=(side[faces,a]<-1.e-4).all(1)
        if unless.all():continue
        for index in np.unique(fidx[~unless]):
            m=slots[index]if index<len(slots)else''
            sel=(fidx==index)&(~unless)
            pane=m in ('SC_glass','SC_laminate') or name.startswith(('Case_Glass','Guard_Pane_','Hull_Glass'))
            dest=glass if pane else solid
            used,f=np.unique(faces[sel].ravel(),return_inverse=True)
            dest.append(((role(obj,g),name),v[used],f.reshape(-1,3)))
    subject,_=bvh(bag)
    scenery,names=bvh(solid)
    laminate,_=bvh(glass)
    picked=Counter()
    total=visible=through=0
    runs=[]
    for y in range(y0,y1):
        row=[]
        for x in range(x0,x1):
            ray=Vector(((x+.5-w*.5)/k,(h*.5-y-.5)/k,-1.))
            start=z0*ray
            ray.normalize()
            hit=subject.ray_cast(start,ray)
            if hit[2]is None:continue
            total+=1
            record_id=1
            index=scenery.ray_cast(start,ray,hit[3]-1.e-6)[2]if scenery else None
            if index is not None:
                record_id,who=names[index]
                picked[who]+=1
            else:
                visible+=1
                if laminate and laminate.ray_cast(start,ray,hit[3]-1.e-6)[2]is not None:through+=1
            if not keep:continue
            if row and row[-1][-1]==record_id and row[-1][1]==x:row[-1][1]+=1
            else:row.append([x,x+1,record_id])
        if row:runs.append([y,row])
    if keep:
        assert total==sum(b-a for y,r in runs for a,b,c in r)
        assert visible==sum(b-a for y,r in runs for a,b,c in r if c==1)
    assert total==visible+sum(picked.values())
    record.update(单独入画=total,实际可见=visible,隔玻璃=through,遮挡物=picked.most_common(),占比=round(visible/total,7)if total else None,行段=runs)
    return record
def run(name,mode,*tests):
    src=SRC/'SC_Arrival.blend'
    scene=bpy.context.scene
    plan=read(EV/'arrival.json')
    assert bpy.app.background and Path(bpy.data.filepath)==src
    assert plan['摘要']==sha(src)==read(EV/'mcp_arrival.json')['摘要']
    out=EV/(name+'.json')
    assert not out.exists()
    frames=list(map(int,tests))or list(range(1,289))
    rows=[]
    t=time.perf_counter()
    targets={}
    for f in frames:
        expect=plan['实测'][f-1]
        info=hit_frame(scene,expect,1280,True)
        rows.append(info)
        if tests or f%12==0 or expect['机位']:
            print('纸袋投影',f,info['袋心首面'],info['实际可见'],info['单独入画'],info['遮挡物'][:2],round(time.perf_counter()-t,1),flush=True)
        if f==52:
            control=hit_frame(scene,expect,1920,True)
            targets['G']=control
            print('固定 G 高分辨率校对',control['单独入画'],control['实际可见'],flush=True)
    if mode=='measure':
        doc=dict(环境='Blender '+bpy.app.version_string,来源=sha(src),实走=sha(EV/'arrival.json'),脚本=sha(Path(__file__)),尺寸=[1280,720],说明='使用独立实走母版的 288 个求值时刻，纸袋按 Parcel 集合的实际三角形统计。通过纸袋投影区每个像素中心各发一条射线。先取没有其他遮挡时袋体的入画像素，再与经过各物体求值包围盒筛选的最近遮挡面比较。透明柜罩与栏板玻璃另列，跳过光束、灯具与不可渲染对象。行段依次是行号和该行的左闭右开像素段，段内第三项为类别。',限制='单样本几何估计，未模拟抗锯齿、折射、雾、明暗和认知阈值。单条袋心射线由原检查表独立提供。零个入画像素时占比不适用。位于袋面前 0.001 毫米以内的数值差不判遮挡。',分类=['空','纸袋可见','店员捏口','顾客托底','顾客扶侧','顾客其余','店员其余','其他物体'],复核=targets,逐帧=rows)
        with out.open('x',encoding='utf8')as file:json.dump(doc,file,ensure_ascii=False,separators=(',',':'))
    print('袋体实际投影检查',len(frames),round(time.perf_counter()-t,1),'秒',flush=True)
if __name__=='__main__':run(*sys.argv[sys.argv.index('--')+1:])
