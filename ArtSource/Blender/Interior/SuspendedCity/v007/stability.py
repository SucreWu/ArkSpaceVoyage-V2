"""只对拍第 61 至 64 帧。隔离 Cycles 的灯光树采样，固定随机种子和所有灯具。"""
import sys,bpy,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
group=OUT/'Sampling'
reference=OUT/'Ascent'
report=OUT/'sampling.json'
spec=json.loads((reference/'sequence.json').read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert spec['母版摘要']==sha(Path(bpy.data.filepath))
assert S.cycles.seed==spec['采样种子'] and not S.cycles.use_animated_seed
assert spec['宽']==1280 and spec['高']==720 and spec['采样']==7
S.render.resolution_x=spec['宽']
S.render.resolution_y=spec['高']
S.render.resolution_percentage=100
S.cycles.samples=spec['采样']
S.render.use_persistent_data=True
S.render.image_settings.file_format='PNG'
S.render.image_settings.color_mode='RGB'
S.render.image_settings.compression=11
S.render.use_motion_blur=False
S.render.threads_mode='FIXED'
S.render.threads=7
S.camera=O['Cam_A']
cfg=S.cycles
before=cfg.use_light_tree
group.mkdir(exist_ok=True)
rows=[]
for name,mode,seq in [('Repeat',before,[62,63]),('Toggle',not before,[61,62,63,64])]:
    cfg.use_light_tree=mode
    for n in seq:
        S.frame_set(n)
        assert S.camera==O['Cam_A']
        dest=group/(name+'_%04d.png'%n)
        raw=reference/('%04d.png'%n)
        if not dest.exists():
            S.render.filepath=str(dest)
            bpy.ops.render.render(write_still=True)
        rows.append(dict(帧=n,原图=sha(raw),复拍=sha(dest),文件=dest.name,灯光树=cfg.use_light_tree,同组=name=='Repeat'))
        print('复拍',mode,n,'文件相同',sha(raw)==sha(dest),flush=True)
data=dict(母版=spec['母版摘要'],原图参数=spec,初始灯光树=before,说明='相同的采样、种子、曝光、机位与每帧几何。原版使用 17 个渲染线程，复拍 7 个。先用同设置复现两帧作为空白对照。',检查=rows)
with report.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)
