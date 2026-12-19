"""使用独立 Blender 后台进程建立本段母版，始终拒绝覆盖已有文件。"""
import bpy,sys
from pathlib import Path
if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError('请在独立空白后台进程运行')
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(Path(__file__).parent))
from kit import *
import near
args=sys.argv[sys.argv.index('--')+1:]
dst=DIR/((args[0] if args else 'SC_D07')+'.blend')
if dst.exists():
    raise FileExistsError('请指定新的独立文件名')
# 独立对照时只启用当前试验所需的变量
trial=args[3] if len(args)>3 else 'all'
if trial=='open':
    import base_town as town
elif trial in ('lip','sea','crown'):
    import lip_town as town
else:
    import town
if trial in ('open','lip'):
    import base_sea as sea
else:
    import sea
if trial in ('open','lip','sea'):
    import base_tree as tree
else:
    import tree
init()
bpy.data.materials["SC_grey"].use_fake_user=True
edge=float(args[1]) if len(args)>1 else 6.84
if trial in ('open','lip','sea','crown'):
    town.floors(edge)
else:
    town.floors(edge,4.3 if trial=='turn' else 5.64)
near.build(len(args)>2 and args[2]=='control')
import views,lift
views.adjacent()
views.route()
for code,title in [('A1','原地俯看交接窗'),('F1','从栏角看柜台'),('R','回街认窗')]:
    bpy.data.objects['Cam_'+code]['label']=title
lift.setup()
town.buildings()
town.horizon()
sea.build()
tree.build()
group('Lighting')
def light(key,typ,loc,target,watts,size):
    data=bpy.data.lights.new(key,typ)
    data.energy=watts
    if typ=='AREA':data.shape='DISK';data.size=size
    elif typ=='SUN':data.angle=math.radians(size)
    o=obj(key,data)
    o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return o
light('Main','SUN',(-38,30,62),(0,19,0),3.2,7)
light('Ocean_Key','AREA',(-14,77,40.4),(-25.2,80.4,42.95),3350,4)
light('Wave_Fill','AREA',(-12,9,40),(-24,11,42.5),2000,4)
light('Shop_Fill','AREA',(-11,15,2.56),(-15,16,1.05),108,3)
light('Inside','AREA',(-24.12,19.6,3.5),(-24,20,0),87,2.2)
light('South','AREA',(-3,-3,14),(1,-26,8),6800,19)
light('Gate','AREA',(-27,5.98,3.5),(-31,6,0),145,2.65)
for name,y in [('D06',30),('D08',6)]:
    light(name+'_Fill','AREA',(23.4,y,2.84),(25.72,y,1.32),82,1.9)
light('North_Fill','AREA',(8,75,21),(-8,119,12),29200,30)
light('Street_Fill','AREA',(9,18,23),(-23,25,11),15600,17)
light('Rail_Fill','AREA',(26,52,33),(48,87,22),14000,24)
for o in bpy.data.collections['Ocean'].objects:o.visible_shadow=False
S.world=bpy.data.worlds.new('Ambient')
S.world.color=(.34,.36,.38)
S.render.engine='CYCLES'
S.cycles.samples=4
S.cycles.max_bounces=1
S.cycles.use_denoising=True
S.render.resolution_x=1920
S.render.resolution_y=1080
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='AgX'
S.view_settings.look='AgX - Medium High Contrast'
S.render.fps=24
S.render.threads_mode='FIXED'
S.render.threads=18
S.render.use_persistent_data=True
S.render.film_transparent=False
S.render.filepath=str(OUT/'View.png')
def shade(sh):
    sh.type='SOLID'
    sh.light='STUDIO'
    sh.studio_light='paint.sl'
    sh.color_type='MATERIAL'
    sh.show_object_outline=False
    sh.show_cavity=True
    sh.cavity_type='BOTH'
    sh.curvature_ridge_factor=1.25
    sh.curvature_valley_factor=1.4
    sh.cavity_ridge_factor=1.15
    sh.cavity_valley_factor=1.75
    sh.show_specular_highlight=False
shade(S.display.shading)
for sc in bpy.data.screens:
    for area in sc.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            shade(view.shading)
            view.clip_end=450
            view.clip_start=.03
            view.overlay.show_overlays=False
            view.region_3d.view_perspective='CAMERA'
            view.region_3d.view_camera_zoom=16
            view.camera=S.camera
            view.show_gizmo=False
bpy.context.view_layer.update()
print('白模物件数',len(bpy.data.objects))
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)