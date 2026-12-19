"""从指定母版回读，以相同曝光和光心输出灰模、四色及关件版本。"""
import bpy,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from kit import *
args=sys.argv[sys.argv.index('--')+1:]
folder,scale,quality,mode,*cameras=args
root=OUT/folder
root.mkdir(exist_ok=True,parents=True)
if mode=='gray':
    bpy.context.view_layer.material_override=bpy.data.materials.get('SC_grey') or material('grey',(.6,.6,.6))
if mode=='bare':
    for key in ['Tree','People','Visitors']:
        g=bpy.data.collections.get(key)
        if g:g.hide_render=True
if int(quality)==0:
    S.render.engine='BLENDER_WORKBENCH'
    S.display.render_aa='8'
else:
    S.cycles.samples=int(quality)
    S.cycles.use_adaptive_sampling=False
S.render.resolution_percentage=int(scale)
for v in cameras:
    t=time.time()
    S.frame_set(410 if v.split('_')[0] in ['F','A','F1','A1','Upper','AF','Return','Look1','Look2','Look3'] else 2)
    S.render.resolution_x=2400 if v.endswith('_wide') else 1920
    S.render.resolution_y=1080
    S.camera=bpy.data.objects['Cam_'+v.split('_')[0]]
    S.render.filepath=str(root/(v+'.png'))
    if Path(S.render.filepath).exists():raise FileExistsError(S.render.filepath)
    bpy.ops.render.render(write_still=True)
    print('完成',v,round(time.time()-t,2),'秒',flush=True)