"""对整跨及两扇全部挂件做行程、直穿和窗套可见性复查。"""
from pathlib import Path
import sys,bpy,json,math
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).parent))
from atelier import *
O=bpy.data.objects
f=OUT/sys.argv[sys.argv.index('--')+1]
G=bpy.data.collections
if f.exists():raise FileExistsError(f)
S.frame_set(52)
dg=bpy.context.evaluated_depsgraph_get()
static={}
leaves={}
vs=[];fs=[];names=[]
for grp in [c for c in G if c.name.startswith('Home_')]:
    for o in grp.objects:
        if o.type not in ('MESH','CURVE','FONT'):continue
        ev=o.evaluated_get(dg)
        me=ev.to_mesh()
        pts=[ev.matrix_world@v.co for v in me.vertices]
        if not pts:continue
        bb=tuple(tuple(fn(v[k] for v in pts) for k in range(3)) for fn in [min,max])
        if 'travel_m' in o:leaves[o.name]=(grp.name[-1],bb,o['travel_m'])
        else:static[o.name]=bb
        if bb[0][2]<1.621 and bb[1][2]>1.619:
            offset=len(vs)
            vs.extend(pts)
            fs.extend(tuple(offset+i for i in poly.vertices) for poly in me.polygons)
            names.extend([o.name]*len(me.polygons))
        ev.to_mesh_clear()
def intersect(bb1,bb2):
    return min(min(u,v)-max(a,b) for a,b,u,v in zip(*[bb1[0],bb2[0],bb1[1],bb2[1]]))>.0001
allHits=[]
def swept(a):
    tag,bb,run=a
    return bb[0],(bb[1][0],bb[1][1]+run,bb[1][2])
for k,a in leaves.items():
    s=swept(a)
    for key,b0 in static.items():
        if intersect(s,b0):allHits.append((k,key))
    for k1,a1 in leaves.items():
        if a[0]<a1[0] and intersect(s,swept(a1)):allHits.append((k,k1))
geo=BVHTree.FromPolygons(vs,fs)
cam=O['Cam_J']
seen={}
for i in range(1920):
    u=(i+.5)/1920
    ray=cam.matrix_world.to_3x3()@V(((2*u-1)*math.tan(radians(44)),0,-1))
    ray.z=0
    q,n,idx,d=geo.ray_cast(cam.location,ray.normalized(),10)
    if idx is None:continue
    k=names[idx]
    if k.startswith(('Home_Reveal','Home_Corner_Stile','Home_Corner_Seal','Home_Corner_Pane','Home_Corner_Crown','Home_StopFront')):
        seen.setdefault(k,[]).append(i)
# 在齐平门槛上模拟 1.83 米净高、半径 25 厘米的路径。
walk=[]
for a,c in [((-19.56,20.9),(-22,20)),((-22,20),(-25,20))]:
    n=math.ceil(math.dist(a,c)/.02)
    walk.extend([(a[0]+(c[0]-a[0])*k/n,a[1]+(c[1]-a[1])*k/n)for k in range(n+1)])
clear=[]
for k,(lo,hi) in (static|{k:a[1]for k,a in leaves.items()}).items():
    if lo[2]>=1.83 or hi[2]<=.002:continue
    clear.append((min(math.hypot(max(0,lo[0]-x,x-hi[0]),max(0,lo[1]-y,y-hi[1]))for x,y in walk)-.25,k))
timing=[]
for num in range(1,289):
    S.frame_set(num)
    loc=[]
    for tag in ['A','B']:
        o=O['Home_Door_'+tag]
        lo,hi=leaves[o.name][1]
        loc.append([round(lo[1]+o.location.y,5),round(hi[1]+o.location.y,5)])
    timing.append([num,*loc,round(max(0,21.2-max(18.8,loc[0][1],loc[1][1])),5)])
a,b=leaves['Home_Door_A'][1],leaves['Home_Door_B'][1]
min_gap=min(bb[0][0]for k,(tag,bb,run) in leaves.items() if tag=='A')-max(bb[1][0] for k,(tag,bb,run)in leaves.items() if tag=='B')
out=dict(母版=Path(bpy.data.filepath).name,行程件=len(leaves),静件=len(static),全程相交候选=allHits,两扇含附属件轨间净余米=round(min_gap,5),
    帘间相搭米=round(timing[0][1][1]-timing[0][2][0],4),开门实测米=timing[51][3],窗套所占像素={k:[min(v),max(v),len(v)]for k,v in seen.items()},
    通行=dict(样点数=len(walk),最小净余米=sorted(clear)[:4],返回='原路返回',门槛上缘=static['Home_Threshold'][1][2]),
    检测边界='挂架、门板、护脚和把手按全部包络扫掠，重叠超过 0.1 毫米列出。另逐帧查开口。水平眼高从锁定 J 相机逐列取首面，玻璃记实体。未模拟夹人、承载、传感器和结构强度。',开口逐帧=timing)
with f.open('x',encoding='utf8') as fp:json.dump(out,fp,indent=2,ensure_ascii=False)
print('相交',allHits,'最小间距',min_gap,'门宽',timing[51][3],'通行',sorted(clear)[:2],'窗套',out['窗套所占像素'])