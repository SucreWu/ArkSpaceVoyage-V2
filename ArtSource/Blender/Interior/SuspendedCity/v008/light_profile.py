"""按已复拍的 Blender 母版测量面灯两轴和镜面可见性，同时与原始灯表逐一对应。"""
from pathlib import Path
import bpy,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
def collect(obj):
    d=obj.data
    a=d.type=='AREA'
    span=[d.size,d.size_y if d.shape in ('RECTANGLE','ELLIPSE')else d.size]if a else None
    tf=obj.matrix_world.copy()
    direction=tuple(-tf.to_3x3().col[2].normalized())
    return dict(id=obj.name,kind=d.type,matrix=[list(t)for t in tf],direction=list(direction),color=list(d.color),energy=d.energy,
        shape=d.shape if a else None,axesM=span,spreadRad=d.spread if a else None,angleRad=getattr(d,'angle',None),
        spotRad=getattr(d,'spot_size',None),spotBlend=getattr(d,'spot_blend',None),radiusM=getattr(d,'shadow_soft_size',None),
        normalize=getattr(d,'normalize',None),useNodes=d.use_nodes,shadow=d.use_shadow,render=not obj.hide_render,
        flags={k:getattr(obj,'visible_'+k,None)for k in ('diffuse','glossy','transmission','volume_scatter','camera')},
        factors={k:getattr(d,k+'_factor',None)for k in ('diffuse','specular','transmission','volume')},
        groups=[q.name for q in obj.users_collection])
def run(label,mode):
    path=Path(bpy.data.filepath)
    required=SRC/'SC_Service.blend'
    s=bpy.context.scene
    assert bpy.app.background and path==required and s.frame_current==52
    changes=read(EV/'service.json')
    assert sha(path)==changes['装配']==read(EV/'mcp_service.json')['摘要']
    source=EV/'Kit/lights.json'
    assert sha(source)==changes['源灯表']==sha(BIN/'lights.json')
    db=read(source)
    delta=changes['控制']['调整前后']
    rows={o.name:collect(o)for o in s.objects if o.type=='LIGHT'}
    assert len(rows)==len(db['luminaires'])==40 and s.view_settings.exposure==db['exposure']
    max_move=0.
    errors=[]
    for old in db['luminaires']:
        k=old['id']
        current=rows[k]
        diff=float(np.abs(np.asarray(old['matrix'])-np.asarray(current['matrix'])).max())
        max_move=max(max_move,diff)
        current['baseEnergy']=old['energy']
        if k in delta:assert [old['energy'],current['energy']]==delta[k]
        elif old['energy']!=current['energy']:errors.append([k,'能量'])
        for field in ('kind','color','shadow'):
            if current[field]!=old[field]:errors.append([k,field])
        if old['kind']=='AREA':assert current['axesM'][0]==old['areaSize']
        if k in delta:print('柜内灯实测',k,current['shape'],current['axesM'],current['energy'],current['flags']['glossy'],flush=True)
    kinds=Counter(v['shape']for v in rows.values()if v['kind']=='AREA')
    print('有效灯表',len(rows),'矩阵最大差',max_move,'变化',errors,'面灯形状',kinds,flush=True)
    if mode=='inspect':return
    assert max_move<.00001 and not errors
    record=dict(source=changes['装配'],baseline=sha(source),frame=52,version=bpy.app.version_string,
        axes='Blender 世界矩阵逐行。direction 取局部负 Z，向量在世界空间。axesM 是灯具参数中未经物体缩放的本地两轴全宽。矩阵保留缩放。锥角、散射角和太阳夹角使用弧度。',
        usage='用于复核 SC_Service 的灯对象。energy 已应用柜灯倍率，baseEnergy 为 lights.json 初值。两表择一使用，勿重复乘系数。保留颜色、形状、镜面可见性及投影方向。仅记录对象级开关，不代表材质节点、环境、遮挡或实际像素贡献。该数值不可直接当作 UE 亮度。',
        control=changes['控制'],matrixError=max_move,areaKinds=dict(kinds),exposure=s.view_settings.exposure,
        whiteBalance=s.view_settings.use_white_balance,temperature=s.view_settings.white_balance_temperature,view=s.view_settings.view_transform,look=s.view_settings.look,
        luminaires=[rows[v['id']]for v in db['luminaires']])
    rec(BIN/(label+'.json'),record)
if __name__=='__main__':run(*sys.argv[sys.argv.index('--')+1:])
