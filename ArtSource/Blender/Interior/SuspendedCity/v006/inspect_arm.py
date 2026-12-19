"""从固定相机逐帧检查折口、袋心和袋底。"""
from pathlib import Path
import bpy,sys,json
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
O=bpy.data.objects
report=OUT/sys.argv[-1]
def hit(eye,p):
    d=p-eye
    ok,h,n,i,o,m=S.ray_cast(dg,eye,d.normalized(),distance=d.length)
    return o.name if ok else '-'
rows=[]
for num in [1,28,38,45,49,52,59,68,76,101,125]:
    S.frame_set(num)
    dg=bpy.context.evaluated_depsgraph_get()
    bag=V((-14.18,16.24,1.15))+O['Bag_Body'].location
    row={k:[hit(O['Cam_'+k].location,bag+Z*z)for z in [-.113,-.065,0,.044,.118]]for k in ['B','G','D','H','R']}
    rows.append([num,row])
    if num==52:print('共同托袋',row)
with report.open('x',encoding='utf8') as fp:json.dump(rows,fp,ensure_ascii=False,indent=2)