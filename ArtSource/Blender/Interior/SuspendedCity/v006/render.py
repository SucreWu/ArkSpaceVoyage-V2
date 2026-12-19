"""按母版实际机位输出。观察相机、灰模、装配图与玩家机位分列，禁止覆盖已有证据。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
folder,pixels,samples,*shots=sys.argv[sys.argv.index('--')+1:]
dst=OUT/folder
dst.mkdir(exist_ok=True)
S.render.resolution_x=int(pixels)
S.render.resolution_y=round(int(pixels)*9/16)
S.render.use_persistent_data=True
if int(samples)<=0:
    S.render.engine='BLENDER_WORKBENCH'
    sh=S.display.shading
    sh.type='SOLID'
    sh.light='STUDIO'
    sh.studio_light='paint.sl'
    sh.color_type='SINGLE' if int(samples)==0 else 'MATERIAL'
    sh.single_color=(.65,.65,.65)
    sh.show_cavity=True
    sh.cavity_type='BOTH'
    sh.show_object_outline=False
    S.display.render_aa='8'
else:S.cycles.samples=int(samples)
if folder.startswith('Clay'):
    bpy.context.view_layer.material_override=bpy.data.materials['SC_clay']
for shot in shots:
    view,_,num=shot.partition('-')
    S.frame_set(int(num or 52))
    S.camera=bpy.data.objects['Cam_'+view]
    file=dst/(shot+'.png')
    if file.exists():raise FileExistsError(file)
    S.render.filepath=str(file)
    bpy.ops.render.render(write_still=True)
    print('完成',file.name,flush=True)