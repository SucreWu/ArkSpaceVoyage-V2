"""三件门口地材属于通行面。只更新职责属性，几何、动作、门宽和扫查容差保持不动。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
if not bpy.app.background or Path(bpy.data.filepath).name!='SC_D07_Sample.blend':raise RuntimeError('只能独立回读此版样段')
target=DIR/'SC_D07_Near.blend'
if target.exists():raise FileExistsError(target)
for k in ['Home_Threshold','Home_Guide','Home_Guide.001']:
    o=bpy.data.objects[k]
    assert max(v.co.z for v in o.data.vertices)<=.00121
    o['role']='floor'
    o['layer']='Ground'
    o['collision']='主通行面接管，不重复造墙'
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)