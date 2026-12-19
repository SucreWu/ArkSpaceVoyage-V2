"""从相同机位拆出反光、发光、漫反射和法向。仅在此后台进程的合成树写出 Cycles 直接计算结果。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
name,*views=sys.argv[sys.argv.index('--')+1:]
assert bpy.app.background and Path(bpy.data.filepath)==HERE/'SC_Light.blend'
folder=OUT/name
folder.mkdir(exist_ok=False)
v=bpy.context.view_layer
for key in ('glossy_direct','glossy_indirect','glossy_color','diffuse_direct','diffuse_indirect','emit','normal','position'):
    setattr(v,'use_pass_'+key,True)
S.use_nodes=True
S.render.use_compositing=True
S.render.resolution_x=1024
S.render.resolution_y=576
S.render.resolution_percentage=100
S.cycles.samples=5
S.render.threads_mode='FIXED'
S.render.threads=7
S.render.use_persistent_data=True
n=S.node_tree
r=n.nodes.new('CompositorNodeRLayers')
print('可用通道',[s.name for s in r.outputs if s.enabled],flush=True)
out=n.nodes.new('CompositorNodeOutputFile')
out.base_path=str(folder)
out.format.file_format='PNG'
out.format.color_depth='16'
out.format.color_mode='RGB'
keys=['Image','GlossDir','GlossInd','GlossCol','DiffDir','DiffInd','Emit','Normal']
for i,k in enumerate(keys):
    src=r.outputs[k]
    assert src.enabled
    if i==0:slot=out.inputs[0]
    else:slot=out.file_slots.new(k)
    n.links.new(src,slot)
records=[]
for item in views:
    key,frame=item.split('-')
    S.frame_set(int(frame))
    S.camera=O['Cam_'+key]
    for i,k in enumerate(keys):out.file_slots[i].path=key+'_'+k+'_'
    bpy.ops.render.render()
    files=[folder/(key+'_'+k+'_'+frame.zfill(4)+'.png')for k in keys]
    records.append(dict(帧=int(frame),机位=key,原始通道={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files}))
    print('已复拍',item,flush=True)
with (OUT/(name+'.json')).open('x',encoding='utf8')as f:
    json.dump(dict(来源=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),说明='同一时刻的 Blender Cycles 输出，直接反光、间接反光、反光色、漫反射与发光分别保留。原始通道经显示变换，不直接相加。',检查=records),f,ensure_ascii=False,indent=2)
