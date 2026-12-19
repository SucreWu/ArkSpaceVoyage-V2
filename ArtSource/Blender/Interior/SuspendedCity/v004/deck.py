"""从真实平台取一组宽松的站位候选，单独检查出餐口，不改变任何机位或模型。"""
import bpy,sys,json,math
from pathlib import Path
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
S=bpy.context.scene
S.frame_set(410)
dg=bpy.context.evaluated_depsgraph_get()
surfaces=[]
for o in dg.objects:
    if o.type!='MESH' or o.hide_render or any(g.hide_render for g in o.users_collection):continue
    corners=[o.matrix_world @ Vector(v) for v in o.bound_box]
    if min(v.x for v in corners)>-13 or max(v.x for v in corners)<-32 or min(v.y for v in corners)>19 or max(v.y for v in corners)<1 or min(v.z for v in corners)>20:continue
    data=o.data
    surfaces.append((o.name,[o.matrix_world @ v.co for v in data.vertices],[tuple(p.vertices) for p in data.polygons]))
def make(only=False):
    v,f,n=[],[],[]
    for name,pts,polys in surfaces:
        if only and name!='Lookout_Deck':continue
        i=len(v)
        v.extend(pts)
        f.extend(tuple(i+j for j in poly) for poly in polys)
        n.extend([name]*len(polys))
    return BVHTree.FromPolygons(v,f),n
deck,_=make(True)
allgeo,names=make()
def test(eye,end):
    d=Vector(end)-eye
    co,no,idx,dist=allgeo.ray_cast(eye,d.normalized(),d.length-.001)
    if idx==None:return '直达'
    return names[idx]
def width_view(p):
    samples=Counter(test(Vector(p),(-14.12,14+.5*j,h)) for j in range(9) for h in [1.1,1.45,1.8,2.15,2.5])
    open_cells=sum(test(Vector(p),(-14.12,15.55+.125*j,1.05+.1*k))=='直达' for j in range(12) for k in range(16))
    return dict(全窗直达=samples['直达'],全窗采样=45,交接区直达=open_cells,交接区采样=192,首面=samples,袋心=test(Vector(p),(-14.18,16.24,1.23)))
sites=[]
counts=Counter()
for a in range(28):
    for b in range(17):
        x,y=-31.75+.5*a,1.5+.5*b
        if deck.ray_cast(Vector((x,y,19.62)),Vector((0,0,-1)),1.625)[0] is None:continue
        # 不先筛掉临边站位，以免过早排除可能的视线。此处不代表可行走性。
        eye=Vector((x,y,19.62))
        window=Counter(test(eye,(-14.12,14+.5*j,h)) for j in range(9) for h in [1.1,1.45,1.8,2.15,2.5])
        counts.update(window)
        sites.append(dict(脚底=[x,y,18],窗面首个物体=window,袋心首面=test(eye,(-14.18,16.24,1.23))))
route=[]
for k in range(61):
    x,y=-25+k*.1,4+k/30
    route.append(dict(坐标=[x,y,19.62],**width_view((x,y,19.62))))
summary=dict(原线A=route[0]['全窗直达'],原线F=route[-1]['全窗直达'],沿途能直视袋心=sum(p['袋心']=='Bag_Body' for p in route),沿途点数=len(route),平台候选=len(sites),每处窗面采样=45,窗面射线=sum(counts.values()),窗面直达=counts['直达'],首面=counts,袋心首面=Counter(i['袋心首面'] for i in sites))
out=Path(__file__).resolve().parent
d=out.parents[4]/'Saved'/'Cabin'/'SuspendedCity'/out.name
if Path(bpy.data.filepath).stem!='SC_D07':
    d=d/Path(bpy.data.filepath).stem[3:]
    d.mkdir(exist_ok=True,parents=True)
(d/'deck.json').write_text(json.dumps(dict(说明='在高台板投影上每 0.5 米取点，眼高 1.62 米。包含临边站位，不限制朝向。窗面 X −14.12，Y 14 至 18，Z 1.10 至 2.50。离散样本不能代替连续域证明或固定镜头。',统计=summary,原线=route,明细=sites),ensure_ascii=False,indent=2),encoding='utf8')
print({k:v for k,v in summary.items() if not isinstance(v,dict)})