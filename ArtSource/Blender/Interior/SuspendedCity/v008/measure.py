"""只读前一阶段的实际母版，以集合、可见构件、修改器和姿态统计试件输入。"""
import bpy,bmesh,json,sys,hashlib,math
from mathutils import Vector
from pathlib import Path
src=Path(__file__).resolve().parent
root=src.parents[4]
ev=root/'Saved/Cabin/SuspendedCity'/src.name
file=src.parent/'v007/SC_Light.blend'
if not bpy.app.background or bpy.data.filepath:raise RuntimeError('只允许空白后台读取')
bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
S=bpy.context.scene
S.frame_set(52)
dg=bpy.context.evaluated_depsgraph_get()
data={'来源':file.name,'SHA256':hashlib.sha256(file.read_bytes()).hexdigest(),'对象':[],'集合':{},'材质':{},'相机':{}}
for m in bpy.data.materials:
    bc=list(m.diffuse_color)
    node=m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
    data['材质'][m.name]=[bc[:3],*[round(node.inputs[k].default_value,4) if node else 0 for k in ('Roughness','Metallic')]]
for o in S.objects:
    if o.type=='CAMERA':
        data['相机'][o.name]={'矩阵':[list(t) for t in o.matrix_world],'焦距毫米':o.data.lens,'水平视场度':math.degrees(o.data.angle),'类型':o.data.type,'传感器宽':o.data.sensor_width,'近远':[o.data.clip_start,o.data.clip_end]}
        continue
    if o.hide_render or any(c.hide_render for c in o.users_collection) or o.type not in ('MESH','CURVE','FONT'):continue
    c=o.users_collection[0].name
    ob=o.evaluated_get(dg)
    points=[ob.matrix_world@Vector(x) for x in ob.bound_box]
    bounds=[(round(min(t),5),round(max(t),5))for t in zip(*points)]
    m=ob.to_mesh()
    def count(me):return sum(len(p.vertices)-2 for p in me.polygons)
    num=count(m)
    bare=count(o.data) if o.type=='MESH' else num
    row=[o.name,c,o.active_material.name if o.active_material else '',bare,num,bounds,[a.type for a in o.modifiers],list(o.keys()),[round(v,5) for v in o.location]]
    ob.to_mesh_clear()
    data['对象'].append(row)
    stat=data['集合'].setdefault(c,[0,0,0])
    for i,v in enumerate([1,bare,num]):stat[i]+=v
with (ev/'survey.json').open('x',encoding='utf8')as h:json.dump(data,h,ensure_ascii=False,indent=1)
print('母版件数',len(data['对象']),flush=True)