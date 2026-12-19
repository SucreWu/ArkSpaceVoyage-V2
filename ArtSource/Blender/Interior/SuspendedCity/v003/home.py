"""核对住宅两扇滑门按标记行程从门袋到门洞的几何外包盒。"""
import bpy,json
from mathutils import Vector
from pathlib import Path
dg=bpy.context.evaluated_depsgraph_get()
bounds={}
for o in dg.objects:
    if o.type!='MESH' or o.hide_render or any(g.hide_render for g in o.users_collection):continue
    pts=[o.matrix_world @ Vector(p) for p in o.bound_box]
    bounds[o.name]=[[min(p[j] for p in pts),max(p[j] for p in pts)] for j in range(3)]
result={}
for name in ['HomeDoor_A','HomeDoor_B']:
    x,y,z=bounds[name]
    dist=bpy.data.objects[name]['close_y']
    swept=[x,[y[0],y[1]+dist],z]
    overlaps=[]
    for key,other in bounds.items():
        if key==name:continue
        if min(min(a[1],b[1])-max(a[0],b[0]) for a,b in zip(swept,other))>.0002:overlaps.append(key)
    result[name]=dict(开门Y=[round(i,3) for i in y],关闭行程米=dist,关门Y=[round(i+dist,3) for i in y],离地米=round(z[0],3),全行程相交=overlaps)
result['双轨扇间净距米']=round(bounds['HomeDoor_A'][0][0]-bounds['HomeDoor_B'][0][1],3)
result['说明']='标定行程用于检查收门空间，含倒角求值外包盒。仅检查几何相交，不包含密封边、实际开关门、人体检测或防夹。'
print(result)
p=Path(__file__).resolve().parent
(p.parents[4]/'Saved'/'Cabin'/'SuspendedCity'/p.name/'home.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')