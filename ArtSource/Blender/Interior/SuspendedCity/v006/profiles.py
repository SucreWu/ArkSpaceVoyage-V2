"""将上段自行设计的枝干和树冠参数写为可手改的控制点，不读旧场景。"""
import bpy,sys
from pathlib import Path
if bpy.data.filepath or not bpy.app.background:raise RuntimeError('只可在空白后台运行')
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(Path(__file__).parent))
from atelier import *
import tree
limbs=[];fans=[]
tree._basin=lambda:None
tree.mesh=lambda *args,**kwargs:None
tree._taper=lambda verts,faces,nodes,segments=8:limbs.append(nodes)
tree._fan=lambda verts,faces,ctr,w,d,h,yaw,phase:fans.append([ctr,w,d,h,yaw,phase])
tree.build()
with (DIR/'tree_profiles.json').open('x',encoding='utf8')as f:json.dump(dict(源='v004/tree.py',枝干=limbs,冠幅=fans),f,ensure_ascii=False,indent=2)
print('主树分段',len(limbs),'冠簇',len(fans))