"""以求值网格复查手、袋、台面，逐帧记录接触与实际网格穿越。正为净空，负为穿入。"""
import bpy,sys,json
from pathlib import Path
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
report=OUT/sys.argv[sys.argv.index('--')+1]
if report.exists():raise FileExistsError(report)
G=bpy.data.collections
O=bpy.data.objects
def tree(obs):
    vs=[]
    fs=[]
    for o in obs:
        ob=o.evaluated_get(dg)
        d=ob.to_mesh()
        i=len(vs)
        vs.extend(ob.matrix_world@v.co for v in d.vertices)
        fs.extend(tuple(i+j for j in p.vertices) for p in d.polygons)
        ob.to_mesh_clear()
    return BVHTree.FromPolygons(vs,fs),vs
table=O['Counter_Top']
hands=mesh_groups(['Hands_Clerk','Hands_Guest'])
main=[o for o in hands if not o.name.endswith('_Nail')]
rows=[]
hit=defaultdict(list)
# 纸袋多件可能嵌套，最近距离按各件闭合外表面单独测算。
for frame in list(range(1,132))+[150,163,200,243,288]:
    S.frame_set(frame)
    dg=bpy.context.evaluated_depsgraph_get()
    bag=[tree([O[k]])[0] for k in ['Bag_Body','Bag_Lip']]
    tab=tree([table])[0]
    gaps={}
    for o in main:
        b,vs=tree([o])
        if tab.overlap(b):hit['Counter_'+o.name].append(frame)
        # 只对相交或接近的手部件计算最近面。未接近时保留实际正距离。
        if frame not in (1,28,42,49,52,54,58,60,61,64,68,77,93,126,163,288) and not any(bb.overlap(b) for bb in bag):continue
        ds=[]
        for bb in bag:
            crossed=bb.overlap(b)
            if crossed:hit[o.name].append(frame)
            nearest=[bb.find_nearest(v) for v in vs]
            ds.append(min((-d if crossed and (v-q).dot(n)<0 else d) for v,(q,n,i,d) in zip(vs,nearest)))
        gaps[o.name]=round(min(ds)*1000,3)
    rows.append(dict(帧=frame,毫米=gaps))
out=dict(文件=Path(bpy.data.filepath).name,抽样帧=len(rows),说明='Blender 求值后掌面与指节网格。距离取手部顶点到袋身或折口最近三角面，发生面相交时按最近面法线估算穿入量，不包含指甲与纸袋压印。',表面相交={k:sorted(set(v)) for k,v in hit.items()},逐帧=rows)
with report.open('x',encoding='utf8') as fp:json.dump(out,fp,ensure_ascii=False,indent=2)
print('抽样帧',len(rows),'最接近时',rows[51]['毫米'])
print('相交',[(k,min(v),max(v)) for k,v in hit.items()])