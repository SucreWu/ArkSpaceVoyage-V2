"""C 仰视出现两道橙弧，按灯具分组取 Cycles 的原始通道，单独关闭候选光源的镜面可见性复查。"""
from pathlib import Path
import bpy,sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import HERE,OUT,O,S
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def locate():
    return {o.name:dict(镜面=o.visible_glossy,全程隐藏=o.hide_render,类型=o.data.type,颜色=list(o.data.color),功率=o.data.energy,位置=list(o.matrix_world.translation))for o in S.objects if o.type=='LIGHT'}
def channels(candidates,name):
    view=bpy.context.view_layer
    current={k.name for k in view.lightgroups}
    assert not current
    groups={}
    for i,key in enumerate(candidates):
        item='Source%02d'%i
        view.lightgroups.add(name=item)
        O[key].lightgroup=item
        groups[item]=key
    S.use_nodes=True
    S.render.use_compositing=True
    n=S.node_tree
    r=n.nodes.new('CompositorNodeRLayers')
    print('发光通道',[s.name for s in r.outputs if s.enabled],flush=True)
    where=OUT/name
    assert not where.exists()
    out=n.nodes.new('CompositorNodeOutputFile')
    out.base_path=str(where)
    out.format.file_format='PNG'
    out.format.color_depth='16'
    out.format.color_mode='RGB'
    for i,k in enumerate(['Image']+['Combined_'+u for u in groups]):
        src=r.outputs[k]
        assert src.enabled
        if i==0:slot=out.inputs[0]
        else:slot=out.file_slots.new(k)
        n.links.new(src,slot)
        out.file_slots[i].path=k+'_'
    return groups
def main(mode,tag,*args):
    source=HERE/'SC_Light.blend'
    assert bpy.app.background and Path(bpy.data.filepath)==source and not (OUT/(tag+'.json')).exists()
    S.frame_set(52)
    S.camera=O['Cam_C']
    S.render.resolution_x=1024
    S.render.resolution_y=576
    S.cycles.samples=5
    S.render.resolution_percentage=100
    S.render.threads_mode='FIXED'
    S.render.threads=6
    locations=locate()
    active=[k for k,v in locations.items()if v['镜面']and not v['全程隐藏']]
    record=dict(来源=sha(source),定位=locations,机位='C',市景帧=52,试验=mode,候选=active,改动={})
    print('可见灯具',active,flush=True)
    if mode in ['scan','groups']:
        parts=channels(list(args)or active,tag)
        record['通道']=parts
        if mode=='groups':bpy.ops.render.render()
    elif mode=='off':
        where=OUT/tag
        where.mkdir(exist_ok=False)
        for key in args:
            assert key in active
            O[key].visible_glossy=False
            record['改动'][key]='仅取消镜面可见性'
        S.render.filepath=str(where/'C.png')
        bpy.ops.render.render(write_still=True)
    else:raise KeyError(mode)
    record['图像']={p.name:sha(p)for p in sorted((OUT/tag).glob('*.png'))}
    with (OUT/(tag+'.json')).open('x',encoding='utf8')as file:json.dump(record,file,ensure_ascii=False,indent=2)
if __name__=='__main__':main(*sys.argv[sys.argv.index('--')+1:])
