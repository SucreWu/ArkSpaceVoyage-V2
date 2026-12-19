"""仅在空白后台进程创建新的早餐亭样板文件。"""
import bpy,sys
from pathlib import Path
if bpy.data.filepath or not bpy.app.background:
    raise RuntimeError('只允许在独立空白后台进程中运行')
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from form import *
import stage
args=sys.argv[sys.argv.index('--')+1:]
name=args[0]
dst=DIR/(name+'.blend')
if dst.exists():raise FileExistsError(dst)
stage.init()
if 'mass' in args:
    import mass
    mass.build('fail' in args)
else:
    import body,shutter,display,brew,service
    body.build()
    shutter.build()
    brew.build()
    display.build()
    service.build()
S.frame_set(1)
bpy.context.view_layer.update()
print('已建立独立物件',len(bpy.data.objects))
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
