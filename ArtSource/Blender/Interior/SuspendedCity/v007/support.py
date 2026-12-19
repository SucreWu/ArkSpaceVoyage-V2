"""在同一母版加设台面高度的观察相机，分别比较三只手与袋底。固定玩家机位保留。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
assert bpy.app.background and Path(bpy.data.filepath)==HERE/'SC_Light.blend'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
plan=json.loads((OUT/'contact_angles.json').read_text('utf8'))
tag,idx,px,spp,*frames=sys.argv[sys.argv.index('--')+1:]
p=plan['记录'][int(idx)]
assert p['光心'][1:]==[15.545,1.035]
folder=OUT/tag
folder.mkdir(exist_ok=True)
camkey=cam('Support',p['光心'],plan['目标'],O['Cam_H'].data.lens)
assert abs(camkey.data.angle_x-radians(88))<.00001 and not camkey.data.dof.use_dof
S.render.resolution_x=int(px)
S.render.resolution_percentage=100
S.render.resolution_y=round(int(px)*9/16)
S.cycles.samples=int(spp)
S.render.threads_mode='FIXED'
S.render.threads=6
S.render.use_persistent_data=True
S.render.use_motion_blur=False
rows=[]
for f in map(int,frames):
    S.frame_set(f)
    S.camera=camkey
    filename=folder/('Support-%d.png'%f)
    if filename.exists():raise FileExistsError(filename)
    S.render.filepath=str(filename)
    bpy.ops.render.render(write_still=True)
    rows.append(dict(帧=f,相对路径=filename.relative_to(OUT).as_posix(),摘要=sha(filename)))
    print('台面近检',f,filename,flush=True)
data=dict(说明='位于台面上方 35 毫米的检查镜头。沿用原母版的帧、曝光和 88 度水平视场，不代表站立视线。未隐藏人物和设备。',母版=sha(Path(bpy.data.filepath)),筛选记录=sha(OUT/'contact_angles.json'),光心=p['光心'],目标=plan['目标'],水平视场=88,采样=int(spp),画幅=[S.render.resolution_x,S.render.resolution_y],记录=rows)
with (OUT/(tag+'.json')).open('x',encoding='utf8')as f:
    json.dump(data,f,ensure_ascii=False,indent=2)
