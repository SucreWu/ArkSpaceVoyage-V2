"""读取保存后的实际动作与求值网格。逐帧核对闭锁、位移和波面，关键帧核对首个可见面。"""
import sys,bpy,hashlib,math,json,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
from water import ROWS,COLS,WIDTH
from bpy_extras.object_utils import world_to_camera_view
from collections import Counter
import numpy as np
file=Path(bpy.data.filepath)
dest=OUT/sys.argv[sys.argv.index('--')+1]
if dest.exists():raise FileExistsError(dest)
report={'来源':file.name,'摘要':hashlib.sha256(file.read_bytes()).hexdigest(),'版本':bpy.app.version_string,'说明':['对重新打开的实际成片母版求值。车体按完整移动包络与静物盒保守比对。电梯按四门与轿底坐标检测，不含玩家控制。','首面射线穿过透光栏板但保留其名称。焦散投光板和局部散射体无表面。首面不代表图像签收。','单片水体以四边面分成两三角后与第 52 帧同序法向点积复核，检查翻折，不替代所有自交验证。']}
S.frame_set(52)
S.render.resolution_x=1920
S.render.resolution_y=1080
S.render.resolution_percentage=100
Z=V((0,0,1))
dg=bpy.context.evaluated_depsgraph_get()
def coords(o):
    vs=o.evaluated_get(dg).data.vertices
    a=np.empty(len(vs)*3,np.float32)
    vs.foreach_get('co',a)
    return a.reshape(-1,3)
def bounds(o):
    pts=[o.matrix_world@V(v) for v in o.bound_box]
    return (np.min(pts,axis=0),np.max(pts,axis=0))
def closest(eye,target):
    a=V(eye);b=V(target)
    d=(b-a).normalized()
    thru=[]
    for k in range(40):
        if (b-a).dot(d)<.00022:return ['直达',thru]
        hit,p,n,idx,o,m=S.ray_cast(dg,a,d,distance=(b-a).length-.0002)
        if not hit:return ['直达',thru]
        if o.visible_camera and not o.hide_render and not any(c.hide_render for c in o.users_collection):
            if o.name.startswith(('Guard_Pane_','Case_Glass','Hull_Glass','Shaft_Main')):
                if o.name not in thru:thru.append(o.name)
            else:return [o.name,thru]
        a=p+d*.00035
    return ['过多交点',thru]
def view(cam,p):
    v=world_to_camera_view(S,cam,V(p))
    return [round(v.x*1920,2),round((1-v.y)*1080,2),bool(v.z>0 and 0<=v.x<=1 and 0<=v.y<=1),bool(v.z>0 and 0<=v.x<=1 and .1<=v.y<=.9)]
lens={}
for row in CFG['对照机位']+CFG['补看机位']:
    k=row['id']
    cam=O['Cam_'+k]
    yaw,pitch=map(radians,[row['yaw'],row['pitch']])
    ray=V((sin(yaw)*cos(pitch),cos(yaw)*cos(pitch),sin(pitch)))
    error=[(cam.location-V(row['eye'])).length,abs(cam.data.angle-radians(88)),(ray-cam.matrix_world.to_3x3()@(-Z)).length]
    assert max(error)<.0001 and not cam.data.dof.use_dof
    lens[k]={'光心偏差米':error[0],'水平视场弧度误差':error[1],'方向偏差':error[2]}
report['镜头']=lens
report['曝光与白平衡']=[S.view_settings.exposure,S.view_settings.use_white_balance,S.view_settings.white_balance_temperature,S.view_settings.white_balance_tint,S.view_settings.view_transform,S.view_settings.look]
report['粒子系统数']=sum(len(o.particle_systems) for o in O)
train=list(C['Train'].objects)
lo,hi=zip(*(bounds(o) for o in train))
lower=np.min(lo,axis=0)-[0,28.32,0]
upper=np.max(hi,axis=0)+[0,6.12,0]
obs=[]
for o in O:
    if o.type!='MESH' or o in train or o.hide_render or not o.visible_camera or not o.visible_get() or o.get('role')=='ignore':continue
    p,q=bounds(o)
    if np.all(p<upper-.0001) and np.all(q>lower+.0001):
        obs.append(o.name)
report['车体包络']={'起止位移米':[6.12,-28.32],'合并下限':lower.tolist(),'合并上限':upper.tolist(),'直线运行与静件外包盒相交候选':obs,'两轨顶标高米':max(bounds(O['Rail_Path'])[1][2],bounds(O['Rail_Path.001'])[1][2])}
def clipped(poly,axis,limit,side):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        na=(a[axis]-limit)*side
        nb=(b[axis]-limit)*side
        if na>=0:out.append(a)
        if na*nb<0:out.append(a.lerp(b,float(na/(na-nb))))
    return out
def separation(o):
    ob=o.evaluated_get(dg)
    m=ob.data
    m.calc_loop_triangles()
    points=[]
    for t in m.loop_triangles:
        poly=[ob.matrix_world@m.vertices[i].co for i in t.vertices]
        for axis in [1,2]:
            poly=clipped(poly,axis,lower[axis],1)
            poly=clipped(poly,axis,upper[axis],-1)
        points.extend(poly)
    if not points:return {'三角面进入行程带':False}
    p=min(points,key=lambda p:p.x)
    return {'三角面进入行程带':True,'最靠近车侧点':list(p),'侧向净距下界米':float(p.x-upper[0])}
report['斜壁复核']={key:separation(O[key]) for key in obs}
report['斜壁方法']='按整车扫掠包络的 Y、Z 上下界裁剪候选物的实际三角面。仅对位于车外侧的候选计算最小 X 与车体最大 X 的差。正数说明整段运行不与该物件相交。'
ocean=O['Ocean_W2']
bm=bmesh.new()
bm.from_mesh(ocean.data)
report['闭合海面']={'边数':len(bm.edges),'非流形边':sum(not e.is_manifold for e in bm.edges),'法线顺序冲突边':sum(not e.is_contiguous for e in bm.edges),'体积立方米':bm.calc_volume(signed=True)}
bm.free()
def gridnorm(v):
    q=v[:len(ROWS)*WIDTH].reshape(len(ROWS),WIDTH,3)
    a=q[:-1,:-1];b=q[:-1,1:];c=q[1:,1:];d=q[1:,:-1]
    return np.concatenate([np.cross(b-a,c-a),np.cross(c-a,d-a)],axis=0)
base=coords(ocean)
ref=gridnorm(base)
pindex=ROWS.index(0)*WIDTH+COLS.index(1.)
lindex=ROWS.index(0)*WIDTH+COLS.index(2.7)
assert np.max(np.abs(base[lindex]-V(ocean['薄沿L'])))<.00001
assert np.max(np.abs(base[pindex]-V(ocean['内凹P'])))<.00001
leaves=[o for o in C['Foliage'].objects]
high=max(leaves,key=lambda o:coords(o)[:,2].max())
idx=np.argmax(coords(high)[:,2])
seed=coords(high)
samplepts=[]
motion=[]
errors=[]
overlap=[]
for frame in range(1,289):
    S.frame_set(frame)
    level=O['Car_Floor'].location.z
    gates={o.name:abs(o.location.y) for o in C['Lift'].objects if o.get('role')=='liftDoor'}
    assert len(gates)==4
    for k,v in gates.items():
        goal=0 if '_G_' in k else 18
        if abs(goal-level)>.0001 and v<1.44999:errors.append([frame,k,'非停靠门开'])
    ys=[o.location.y for o in train]
    if max(ys)-min(ys)>.0001 or abs(ys[0]+(frame-52)*.12)>.0001:errors.append([frame,'三节车相对位移异常'])
    surf=coords(ocean)
    norm=gridnorm(surf)
    flips=int(np.count_nonzero(np.einsum('ijk,ijk->ij',ref,norm)<=0))
    if flips:errors.append([frame,'三角面反向',flips])
    cur=coords(high)
    delta=cur-seed
    if np.max(np.abs(delta[::8]))>.00001:errors.append([frame,'叶柄偏移'])
    motion.append({'帧':frame,'轿底米':round(level,6),'两层厅门闭合米':[round(gates['LiftDoor_'+p],5) for p in ('G_S','G_N','U_S','U_N')],'列车位移米':round(ys[0],5),'袋体位移':[round(k,5) for k in O['Bag_Body'].location],'波面最大位移米':round(float(np.sqrt(np.sum((surf-base)**2,axis=1)).max()),5),'主浪薄沿位置':[round(float(v),5) for v in surf[lindex]],'高处叶簇最大位移米':round(float(np.sqrt(np.sum(delta**2,axis=1)).max()),5)})
    if frame in [1,28,52,68,126,184,238,288]:
        bag=V((-14.18,16.24,1.15))+O['Bag_Body'].location
        spots={'袋心':bag,'主树上缘':cur[idx],'内凹P':surf[pindex],'薄沿L':surf[lindex],'车底轴':(56.5,84+ys[0],28.32),'车侧下缘':(55.24,84+ys[0],28.44),'中央窗柱':(55.16,84+ys[0],29.6),'车窗':(55.165,84.77+ys[0],29.41)}
        result={}
        for key in ('A','B','C','G','D','H','F','A1','F1'):
            cam=O['Cam_'+key]
            result[key]={tag:[view(cam,p),closest(cam.location,p)] for tag,p in spots.items()}
        samplepts.append({'帧':frame,'首面':result})
    if frame%24==0:print('校核到',frame,flush=True)
for k,v in report['斜壁复核'].items():
    if v.get('侧向净距下界米',1)<0:errors.append([k,'车侧净距需核实'])
report['异常']=errors
report['逐帧']=motion
report['抽查']=samplepts
report['汇总']={'帧数':len(motion),'门或运动异常':len(errors),'入画复核帧':len(samplepts),'最大叶尖位移米':max(d['高处叶簇最大位移米'] for d in motion),'海面最大位移米':max(d['波面最大位移米'] for d in motion)}
print('运动复核',report['汇总'],'障碍候选',obs,'水体',report['闭合海面'],flush=True)
dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
