"""读取街面、高台、梯井、轿厢和灯光边界。坐标取第 52 帧求值网格，门状态另列。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import geometry
from elements import *
S=geometry.scene()
O=bpy.data.objects
D=bpy.context.evaluated_depsgraph_get()
panels={};lamps=[];doors={}
for o in S.objects:
    if o.type=='LIGHT' and not o.hide_render:
        d=o.data
        lamps.append({'id':o.name,'kind':d.type,'matrix':[list(r) for r in o.matrix_world],'color':list(d.color),'energy':d.energy,'areaSize':getattr(d,'size',None),'radius':getattr(d,'shadow_soft_size',None),'angle':getattr(d,'angle',None),'cone':getattr(d,'spot_size',None),'shadow':d.use_shadow,'groups':[c.name for c in o.users_collection]})
    if o.get('role') not in ('floor','car') or o.type!='MESH':continue
    ob=o.evaluated_get(D)
    p=[tuple(ob.matrix_world@v.co)for v in ob.data.vertices]
    z=max(x[-1]for x in p)
    polys=[]
    for f in ob.data.polygons:
        if len(f.vertices)>=3 and all(abs(p[i][2]-z)<.00018 for i in f.vertices):
            polys.append([[round(p[i][0],6),round(p[i][1],6)]for i in f.vertices])
    panels[o.name]={'id':o.name,'role':o.get('role'),'layer':o.get('layer','Car' if o.get('role')=='car' else 'Ground'),'z':round(z,6),'outline':polys,'bounds':limits(np.asarray(p))}
for i in (1,12,46,52,54,144,238,246,280,288):
    S.frame_set(i)
    d={}
    for o in S.objects:
        if o.get('role') not in ['car','liftDoor']:continue
        ob=o.evaluated_get(D)
        v=np.asarray([tuple(ob.matrix_world@t.co)for t in ob.data.vertices])
        d[o.name]=np.round(np.array(limits(v)),6).tolist()
    doors[i]=d
S.frame_set(52)
w=O['Ocean_W2'];m=w.data
print('水体网格',len(m.vertices),len(m.polygons),w.location[:],list(m.polygons[0].vertices),m.polygons[0].use_smooth,[(a.name,a.domain,a.data_type)for a in m.attributes if not a.name.startswith('.')],flush=True)
print('平台',[(k,len(p['outline']),p['z'])for k,p in panels.items()],len(lamps),flush=True)
rec(EV/'foundation.json',dict(来源=sha(PREV),顶面=panels,换层采样=doors,灯具=lamps,曝光=S.view_settings.exposure,视图=S.view_settings.view_transform,对比=S.view_settings.look))
