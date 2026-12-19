"""将中级截面候选逐件导回独立空文件，按原枢轴放置，并复查实际取杯、开窗和抽盘。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
from roundtrip import import_one,at,light,camera
from articulation import assembly,check_slot
from counter_lod import params
ids=('L2','L3','R3','R2')
def inspect_motion(tag):
    model,parts,g,moves,_=assembly(['Kit'])
    older=assembly(['Kit'],1)
    newer=assembly([tag],1)
    assert set(newer[0])==set(ids)
    for k in params['Mixed']:
        mid=newer if k in ids else older
        assert np.array_equal(model[k],mid[0][k])and moves[k]==mid[3][k]
        for ref in parts[k]:g.pop(ref)
        parts[k]=mid[1][k]
        for ref in parts[k]:g[ref]=mid[2][ref]
    rows=check_slot(model,parts,g,moves,list(read(EV/'kit_movement.json')['明细']))
    info=dict(方案=tag,检查位置=sum(q['检查位置']for q in rows.values()),相交位置=sum(q['相交位置']for q in rows.values()),逐项=rows)
    print('切换后的取件',info['检查位置'],info['相交位置'],flush=True)
    assert info['检查位置']==11153
    return info
def build(tag):
    choice=EV/tag
    target=SRC/('SC_'+tag+'.blend')
    checked=read(EV/('Check'+tag+'.json'))
    assert checked['错误']==checked['警告']==0 and checked['数量']==2
    assert bpy.app.background and not bpy.data.filepath and not target.exists()
    movement=inspect_motion(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    assert not s.objects
    s.name='D07_'+tag
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    s.frame_start=s.frame_end=52
    s.frame_set(52)
    s.render.fps=24
    s.render.resolution_x=1280
    s.render.resolution_y=720
    s.render.resolution_percentage=100
    s.render.engine='CYCLES'
    s.cycles.samples=16
    s.cycles.use_denoising=True
    s.render.filepath='//SC_'+tag+'.png'
    records={}
    assignment={}
    for path in sorted((choice/'Meshes').rglob('*.glb')):
        meta=read(path.with_suffix('.json'))
        assert meta['lod']==1 and meta['key'] in ('Tray_Bun','Tray_Roll')
        reference=read((EV/'Kit'/meta['uri']).with_suffix('.json'))
        for key in ('origin','description','motion','collision','instances','lod','key'):assert meta[key]==reference[key]
        o,trace=import_one(path,meta)
        records[meta['key']]=trace
        for i,ins in enumerate(meta['instances']):
            item=o.copy()if i else o
            if i:s.collection.objects.link(item)
            at(item,ins,meta,1)
            label=ins['id']
            item.name=label+'_'+tag
            item['study']=tag
            item['modelHash']=meta['sha256']
            item.hide_render=False
            item.hide_set(False)
            assignment[label]=item.name
        print('空文件回读',tag,meta['key'],trace['位置误差米'],trace['重算切线最大角差'],trace['重算手性相反角点数'],flush=True)
    assert set(assignment)==set(ids) and len(s.objects)==4
    c=(-14.32,14.69,1.37)
    s.camera=camera(s,'Rack',(-13.09,14.9,1.65),c,39)
    light(s,'Key',(-13.68,14.29,2.4),c,29,1.,(1.,.78,.6))
    light(s,'Fill',(-13.8,15.3,1.1),c,6.,.7,(.63,.77,1.))
    s.world=bpy.data.worlds.new('Study')
    s.world.color=(.077,.103,.11)
    s['note']='陈列盘中级试验，只保留两种原型共四个实际实例。架体和角包不在此处。独立检查灯光。'
    if bpy.context.screen:
        for a in bpy.context.screen.areas:
            if a.type=='VIEW_3D':
                space=a.spaces.active
                space.region_3d.view_perspective='CAMERA'
                space.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    assert {o.name for o in scene.objects if o.type=='MESH' and not o.hide_render}==set(assignment.values())
    assert len(bpy.data.libraries)==0 and all(x.packed_files for x in bpy.data.images if x.source=='FILE'and x.users)
    data=dict(批次=tag,空文件初始网格数=0,相同实例与行程=True,输入报告=sha(EV/(tag+'.json')),格式校验=sha(EV/('Check'+tag+'.json')),原试装=sha(EV/'Kit/instances.json'),文件=sha(target),检查=records,实例=assignment,动作=movement,独立母版=target.name)
    rec(EV/('Read'+tag+'.json'),data)
if __name__=='__main__':build(sys.argv[-1])
