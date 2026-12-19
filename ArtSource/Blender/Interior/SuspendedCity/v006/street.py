"""仅在独立空场景重建选定样板，远景保持 v004 范围。"""
import sys,bpy
from pathlib import Path
if not bpy.app.background or bpy.data.filepath:raise RuntimeError('仅可在独立空白后台进程中运行')
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
import kit,district,views,lift,sea,actors,gesture,landing,residence,arbor
name,*flags=sys.argv[sys.argv.index('--')+1:]
dst=HERE/(name+'.blend')
if dst.exists():raise FileExistsError(dst)
kit.CFG=CFG
kit.init()
kit.MATS['shell'].name='SC_urban'
kit.MATS['grey'].use_fake_user=True
palette()
S.name='D07_Prototype'
gesture.cameras()
landing.cameras()
arbor.cameras()
residence.cameras()
views.route()
for key in ['A1','F1','R']:bpy.data.objects['Cam_'+key]['auxiliary']=True
kiosk()
actors.fabrics()
gesture.baggage()
for who in gesture.ORIGIN:actors.build(who)
residence.walls(True)
residence.details()
residence.move_doors()
landing.build(True)
arbor.build(True)
district.floors(6.84)
views.adjacent()
lift.setup()
district.buildings()
district.horizon()
sea.build()
group('Lighting')
light('Main',(-38,30,62),(0,19,0),3.2,7,(1,.942,.862),typ='SUN')
light('Ocean_Key',(-14,77,40.4),(-25.2,80.4,42.95),3350,4)
light('Wave_Fill',(-12,9,40),(-24,11,42.5),2000,4)
light('Shop_Fill',(-11,15,2.56),(-15,16,1.05),108,3)
light('Shop_Till',(-13.35,16,2.79),(-14.5,16,1.21),68,4.05,(1,.74,.474),.16)
light('Shop_Cook',(-16.5,16,2.89),(-18.6,16,1.32),122,3.7,(1,.65,.382),.42)
light('South',(-3,-3,14),(1,-26,8),6800,19)
light('Gate',(-27,5.98,3.5),(-31,6,0),145,2.65)
for port,y in [('D06',30),('D08',6)]:
    light(port+'_Fill',(23.4,y,2.84),(25.72,y,1.32),82,1.9)
light('North_Fill',(8,75,21),(-8,119,12),29200,30)
light('Street_Fill',(9,18,23),(-23,25,11),15600,17)
light('Rail_Fill',(26,52,33),(48,87,22),14000,24)
for ob in bpy.data.collections['Ocean'].objects:ob.visible_shadow=False
S.world=bpy.data.worlds.new('Ambient')
S.world.color=(.34,.36,.38)
S.render.engine='CYCLES'
S.cycles.samples=8
S.cycles.max_bounces=7
S.cycles.transmission_bounces=6
S.cycles.transparent_max_bounces=10
S.cycles.diffuse_bounces=2
S.cycles.glossy_bounces=2
S.cycles.use_denoising=True
S.render.resolution_x=1920
S.render.resolution_y=1080
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='AgX'
S.view_settings.look='AgX - Medium High Contrast'
S.render.fps=24
S.render.threads_mode='FIXED'
S.render.threads=16
S.render.use_persistent_data=True
S.render.film_transparent=False
S['scope']='一个档口、两名成年人、一个转角、一个树池和一跨栏杆。其余是 v004 空间参照。'
save(dst,'H',52)
