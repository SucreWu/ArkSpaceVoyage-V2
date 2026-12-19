"""开窗时把纸袋从台面抬起 80 毫米，接回上段同一组姿态和固定眼位。"""
import bpy,sys,hashlib,json,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from form import *
S.frame_set(1)
c=bpy.data.collections['Pose']
c.hide_render=False
c.hide_viewport=False
for ob in bpy.data.collections['Parcel'].objects:ob.location.z+=.08
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
n,v,f=[],[],[]
for o in dg.objects:
    if o.type not in ('MESH','CURVE') or o.hide_render or o.name.startswith('Studio'):continue
    m=o.to_mesh()
    i=len(v)
    v.extend(o.matrix_world@p.co for p in m.vertices)
    f.extend(tuple(i+k for k in p.vertices) for p in m.polygons)
    n.extend([o.name]*len(m.polygons))
    o.to_mesh_clear()
geo=BVHTree.FromPolygons(v,f)
target=Vector((-14.18,16.24,1.23))
def hit(eye,p=target):
    u=Vector(p)-eye
    h,_,idx,d=geo.ray_cast(eye,u.normalized(),u.length-.0001)
    return n[idx] if idx is not None else '无阻挡'
views={}
for cam in CFG['对照机位']+CFG['补看机位']:
    key=cam['id']
    o=bpy.data.objects['Cam_'+key]
    eye=o.location
    assert (eye-Vector(cam['eye'])).length<.00002 and abs(o.data.angle-math.radians(88))<.00001
    uv=world_to_camera_view(S,o,target)
    views[key]=dict(光心=cam['eye'],朝向=cam['yaw'],仰角=cam['pitch'],首面=hit(eye),画内=0<=uv.x<=1 and 0<=uv.y<=1 and uv.z>0,基于1920画幅的像素=[round(uv.x*1920,2),round((1-uv.y)*1080,2)])
route=[hit(Vector((-25+k*.1,4+k/30,19.62))) for k in range(61)]
window={}
for key in ['A','F']:
    p=Vector(views[key]['光心'])
    window[key]=Counter(hit(p,(-14.12,14+.5*j,h)) for j in range(9) for h in [1.1,1.45,1.8,2.15,2.5])
orig=OUT.parent/'v004'/'deck.json'
prev=json.loads(orig.read_text('utf8'))['统计']
# 员工入内，先穿过门槛，再向街侧转，避开后厨设备。胶囊半径 0.25 米。
steps=[(-17.77,19.56),(-17.77,18.35),(-16.51,17.97),(-15.3,16.65),(-14.8,15.95)]
checks=[]
for a,b in zip(steps,steps[1:]):
    num=math.ceil(math.dist(a,b)/.025)
    for i in range(num+1):
        x,y=[u+(z-u)*i/num for u,z in zip(a,b)]
        checks.append((x,y))
# 独立导航检查只测空间，不放等候者和店员本人。
bad=set()
clear=[]
for o in dg.objects:
    if o.type!='MESH' or o.hide_render or any(g.name in ('Pose','Parcel','01_Studio') for g in o.original.users_collection):continue
    verts=[o.matrix_world@Vector(p) for p in o.bound_box]
    lo=[min(pt[i] for pt in verts) for i in range(3)]
    hi=[max(pt[i] for pt in verts) for i in range(3)]
    if lo[2]>=1.8 or hi[2]<=.002:continue
    def gap(x,y):
        return math.hypot(max(0,lo[0]-x,x-hi[0]),max(0,lo[1]-y,y-hi[1]))
    d=min(gap(x,y) for x,y in checks)
    clear.append((round(d-.25,4),o.name))
    if d<.24999:bad.add(o.name)
report=dict(母版=Path(bpy.data.filepath).name,摘要=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    说明='棚内单亭。使用 v004 的脚位、姿态和交接点。只测本亭与姿态，不含平台栏边。上一版完整街景结果分开记录。透明玻璃按实体遮挡。画外不算可见。',固定及补看=views,沿栏首面=Counter(route),上版完整街景直达=prev['沿途能直视袋心'],窗面各45点=window,
    员工进门=dict(路线=steps,抽样数=len(checks),方法='净高 1.8 米，半径 0.25 米，按 25 毫米以下间距检查开门状态的物件世界包围盒。门槛 1 毫米按地面处理。不检查动态关门、跨步或员工持物。',干涉候选=sorted(bad),最小剩余净距米=sorted(clear)[:4]))
file=OUT/sys.argv[-1]
with file.open('x',encoding='utf8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
print('视线',Counter(route),window,'净空',sorted(clear)[:4])
print([(k,views[k]['首面'],views[k]['画内']) for k in ['G','D','H','A','A1','F1','R']])
