"""从指定母版独立回读。固定机位不裁切，辅助镜头单列。"""
import bpy,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from form import *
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
    sh.show_object_outline=True
    S.display.render_aa='8'
else:S.cycles.samples=int(samples)
if folder.startswith('Clay'):
    bpy.context.view_layer.material_override=bpy.data.materials['SC_clay']
if folder.startswith('Player'):
    c=bpy.data.collections['Pose']
    c.hide_render=False
    c.hide_viewport=False
    for ob in bpy.data.collections['Parcel'].objects:ob.location.z+=.08
for shot in shots:
    view,_,num=shot.partition('-')
    S.frame_set(int(num or 1))
    S.camera=bpy.data.objects['Cam_'+view]
    file=dst/(shot+'.png')
    if file.exists():raise FileExistsError(file)
    S.render.filepath=str(file)
    bpy.ops.render.render(write_still=True)
    print('完成',file.name,flush=True)
