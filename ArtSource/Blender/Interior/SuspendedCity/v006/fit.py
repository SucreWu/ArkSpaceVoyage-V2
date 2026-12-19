"""人物与营业设备动态净空复核，站位与转身另用保守包络验证。"""
from pathlib import Path
import bpy,sys,json,math
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
O=bpy.data.objects
G=bpy.data.collections
report=OUT/sys.argv[sys.argv.index('--')+1]
if report.exists():raise FileExistsError(report)
def bounds(o):
    if o.type=='CURVE':
        data=o.to_mesh()
        pts=[o.matrix_world@v.co for v in data.vertices]
        o.to_mesh_clear()
    else:pts=[o.matrix_world@V(v) for v in o.bound_box]
    return tuple(min(p[k] for p in pts) for k in range(3)),tuple(max(p[k] for p in pts) for k in range(3))
def tree(ob):
    d=ob.to_mesh()
    t=BVHTree.FromPolygons([ob.matrix_world@pt.co for pt in d.vertices],[p.vertices[:] for p in d.polygons])
    ob.to_mesh_clear()
    return t
def overlaps(a,b):
    return all(a[0][i]<b[1][i] and b[0][i]<a[1][i] for i in range(3))
def dz(a,b):
    return math.sqrt(sum(max(0,lo-hi2,lo2-hi)**2 for lo,hi,lo2,hi2 in zip(*a,*b)))
live=mesh_groups(['Hands_Clerk','Hands_Guest','Faces_Clerk','Faces_Guest','Clothes_Clerk','Clothes_Guest'])
env=mesh_groups(['Display','Brew','Counter','Piers','Carcass','Arms','Door','Roof','Shutter','Service','Canopy'])
S.frame_set(52)
dg=bpy.context.evaluated_depsgraph_get()
static={o.name:bounds(o.evaluated_get(dg)) for o in env}
near={k:v for k,v in static.items() if overlaps(v,((-15.23,15.36,0),(-12.76,16.9,1.94)))}
clear=defaultdict(lambda:(100,''))
hit=defaultdict(list)
cache={}
feet=[]
for f in list(range(1,139))+[152,163,200,234,288]:
    S.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get()
    moving={}
    for o in live:
        ob=o.evaluated_get(dg)
        bb=bounds(ob)
        if 'Outsole_' in o.name:feet.append(bb[0][2])
        if bb[0][2]>1.89:continue
        for key,fix in near.items():
            if not overlaps(bb,fix):continue
            if key not in cache:cache[key]=tree(O[key].evaluated_get(dg))
            if o.name not in moving:moving[o.name]=tree(ob)
            if moving[o.name].overlap(cache[key]):hit[o.name+' × '+key].append(f)
        if f in [1,28,52,75,109,137]:
            for key in ['Case_Tray_R1','Case_Tray_R3','Brew_Left_Grip','Brew_Right_Grip','Brew_Left_Cup','Brew_Right_Cup','Case_Hatch_R']:
                clear[key]=min(clear[key],(round(dz(bb,static[key]),4),o.name))
def path(points):
    for a,b in zip(points,points[1:]):
        count=max(1,math.ceil(math.dist(a,b)/.02))
        for k in range(count+1):yield [p+(q-p)*k/count for p,q in zip(a,b)]
def capsule(points,r,extra=None):
    crowd=[*path(points)]
    records=[]
    for key,(lo,hi) in (static|dict(extra or {})).items():
        if hi[2]<=.002 or lo[2]>=1.83:continue
        dist,x,y=min((math.hypot(max(lo[0]-x,0,x-hi[0]),max(lo[1]-y,0,y-hi[1]))-r,x,y) for x,y in crowd)
        records.append([round(dist,4),key,[round(x,4),round(y,4)]])
    return dict(半径=r,路径=points,样点=len(crowd),最小余量米=sorted(records)[:4],干涉=[k for v,k,pt in records if v<0])
entry=capsule([(-17.77,19.56),(-17.77,18.35),(-16.51,17.97),(-15.3,16.65),(-14.8,15.95)],.25)
# 右上盘整件退回 405 毫米，留出手的位置再转身。以 460 毫米半径包住盘、手和围裙。
tray=static['Case_Tray_R3']
trayOut=[(x-.405,y,z+.003) for x,y,z in tray]
turn=capsule([(-15.12,15.09),(-15.54,15.09),(-15.61,15.03),(-16.12,15.03),(-17.36,15.03)],.46)
fail=capsule([(-14.81,15.09),(-14.83,15.09)],.46)
q=[(-13.48,16.306),(-12.47,16.24),(-11.49,16.18),(-10.54,16.12)]
queue=capsule(q,.35)
queue['最近相邻净距']=round(min(math.dist(a,b) for a,b in zip(q,q[1:]))-.7,3)
queue['至中央净带']=round(-8-max(x for x,y in q)-.35,3)
queue['说明']='按顾客脚位和三个等候位置检查占地，不加人物。'
out=dict(母版=Path(bpy.data.filepath).name,场景静件=len(static),人物网格=len(live),动态采样帧=143,穿插=hit,手柄托盘等静置时净距下界米=clear,鞋底高度米=[min(feet),max(feet)],员工进门=entry,取盘后原地转身=fail,取盘后退再转身=turn,上盘出柜后范围=trayOut,排队=queue,说明='营业态不关卷帘。第 1 至 138 帧逐帧及 5 个尾帧计入人体对设备求值三角面检测。设备净距按 6 帧包围盒估算。平面包络每 20 毫米以内取点，未模拟持盘步态。')
with report.open('x',encoding='utf8') as fp:json.dump(out,fp,ensure_ascii=False,indent=2)
print('碰撞',[(k,min(v),max(v))for k,v in hit.items()],'落地',out['鞋底高度米'])
for t in [entry,fail,turn,queue]:print(t['最小余量米'][0],t['干涉'])