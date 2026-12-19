"""从存盘的逐件重组版复算两块水每级在时间轴上的实际移动，检查关键姿态。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seam import *
from roundtrip import array
s=bpy.context.scene
o=bpy.data.objects
target=SRC/'SC_Surface.blend'
assert Path(bpy.data.filepath)==target and sha(target)==read(EV/'adapt.json')['输出']
water={}
for z in s.objects:
    if z.get('group')!='Wave':continue
    z.hide_set(False)
    z.hide_render=False
    idx=array(z.data.loops,'vertex_index',1,np.int32).ravel()
    a=array(z.data.uv_layers[1].data,'uv',2)
    v=np.zeros((len(z.data.vertices),2))
    v[idx]=a
    loc=np.flatnonzero(abs(v[:,1]-.5)<1.e-6)
    indices=loc[np.argsort(v[loc,0])]
    assert len(indices)==102
    water[('Near' if 'Near'in z.name else 'Far',z['lod'])]=(z,indices)
assert len(water)==6
phases=factors(np.arange(1,289))
rest=water['Near',0]
p=array(rest[0].data.vertices,'co',3)[rest[1]].astype(np.float64)+np.asarray(rest[0].location)
reference=displacement(p,basis(p,np.ones(len(p))),phases)
dg=bpy.context.evaluated_depsgraph_get()
gap=np.zeros((3,3))
frames=[];snap=[]
for i in range(1,289):
    s.frame_set(i)
    seam={}
    for key,(obj,ids) in water.items():
        ev=obj.evaluated_get(dg)
        xyz=array(ev.data.vertices,'co',3).astype(np.float64)
        seam[key]=xyz[ids]+np.asarray(ev.location)
    at=np.array([[np.linalg.norm(seam['Near',j]-seam['Far',k],axis=1).max() for k in range(3)] for j in range(3)])
    gap=np.maximum(gap,at)
    err=max(float(np.linalg.norm(q-reference[i-1],axis=1).max()) for q in seam.values())
    frames.append([i,float(at.max()),err])
    if i in [8,23,52,82,129,148,197,200,213,260,288]:
        row={'帧':i,'实例':{}}
        for k in ['Slide_A','Slide_B','Staff_Door','Hatch_L','L2','Filter_Left','Cup_L']:
            obj=o[k+'_L0'].evaluated_get(dg)
            row['实例'][k]={'位移米':(np.array(obj.location)-np.array(obj['origin_m'])).round(7).tolist(),'绕Z度':round(float(np.degrees(obj.rotation_euler.z)),5)}
        snap.append(row)
result={'文件':target.name,'摘要':sha(target),'组合最大缝隙米':gap.tolist(),'相对解析解最大误差米':max(q[2]for q in frames),'逐帧数据':'每行依次为帧号、九组最大间隙米、相对世界行波最大误差米。','水体':frames,'刚体':snap}
print('最大实测间隙米',float(gap.max()),'相位位移误差米',result['相对解析解最大误差米'],flush=True)
assert gap.max()<1.e-5 and result['相对解析解最大误差米']<.00002
for i,k,d in [(23,'Slide_A',[0,1.26,0]),(23,'Slide_B',[0,2.53,0]),(82,'Staff_Door',[-1.13,0,0]),(129,'Hatch_L',[0,.76,0]),(148,'L2',[-.405,0,.003]),(213,'Filter_Left',[-.62,0,-.019]),(260,'Cup_L',[-.45,0,.008])]:
    r=next(q for q in snap if q['帧']==i)['实例'][k]
    assert np.linalg.norm(np.array(r['位移米'])-d)<.00001,(k,r,d)
    if k=='Filter_Left':assert abs(r['绕Z度']-28)<.001
for r in [q for q in snap if q['帧'] in (52,288)]:
    assert max(np.linalg.norm(v['位移米']) for v in r['实例'].values())<1.e-5
rec(EV/'surface_check.json',result)
