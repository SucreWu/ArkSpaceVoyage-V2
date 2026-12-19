"""从游戏用检修甲网格生成近景材质检视图，不更改建模源文件。"""
from math import radians
import os
import sys
from pathlib import Path
import bpy
from mathutils import Vector

source=Path(os.environ["ROOM_ART"])/"SuspendedRooms.blend"
root=Path(os.environ["ROOM_SAVE"])
dest=root/os.environ.get("ROOM_SHEET","MechaSheet01")
dest.mkdir(exist_ok=False)
studio = os.environ.get("ROOM_STUDIO") == "1"
if studio:
    if not bpy.app.background:
        raise RuntimeError("检修转台需要从后台进程单独导出")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(source), link=False) as (catalog, assets):
        assets.meshes = ["SM_CR_Rig", "SM_CR_Turntable"]
else:
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
mesh=bpy.data.meshes["SM_CR_Rig"]
mesh.calc_loop_triangles()
height=max(v.co.z for v in mesh.vertices)-min(v.co.z for v in mesh.vertices)
assert abs(height-209.3)<.02
scene=bpy.context.scene if studio else bpy.data.scenes.new("检修甲工作室")
bpy.context.window.scene=scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=.01
scene.unit_settings.length_unit="METERS"
scene.render.engine="CYCLES"
scene.render.resolution_x=int(os.getenv("ROOM_SHEET_WIDTH","1680"))
scene.render.resolution_y=round(scene.render.resolution_x*1.08)
scene.render.resolution_percentage=100
scene.render.threads_mode="FIXED"
scene.render.threads=6
scene.cycles.samples=int(os.getenv("ROOM_SHEET_SAMPLES","96"))
scene.cycles.use_denoising=True
scene.cycles.denoiser="OPENIMAGEDENOISE"
scene.render.filter_size=1.05
scene.view_settings.look="AgX - Medium High Contrast"
scene.cycles.max_bounces=3
scene.view_settings.exposure=-1.22
scene.world=bpy.data.worlds.new("检视环境")
scene.world.color=(.034,.043,.054)
camera=bpy.data.cameras.new("正交投影")
camera.type="PERSP"
camera.ortho_scale=569
camera.clip_start=1.
camera.clip_end=2500
eye=bpy.data.objects.new("工作室",camera)
scene.collection.objects.link(eye)
scene.camera=eye
eye.location=(-670,0,105.5)
eye.rotation_euler=Vector((1,0,0)).to_track_quat("-Z","Y").to_euler()

def lamp(name,xyz,energy,w,h,rgb,target=(0,0,117)):
    data=bpy.data.lights.new(name,"AREA")
    data.shape="RECTANGLE"
    data.energy=energy*3850
    data.size=w
    data.size_y=h
    data.color=rgb
    light=bpy.data.objects.new(name,data)
    scene.collection.objects.link(light)
    light.location=xyz
    light.rotation_euler=(Vector(target)-Vector(xyz)).to_track_quat("-Z","Y").to_euler()


suit=bpy.data.objects.new("潮卫",mesh)
scene.collection.objects.link(suit)
suit.rotation_euler.z=radians(float(os.environ.get("TIDE_ANGLE","-24")))
aim=float(os.environ.get("TIDE_AIM","158"))
zoom=float(os.environ.get("TIDE_ZOOM","369"))
eye.location=(-zoom,0,aim-11)
eye.rotation_euler=(Vector((0,0,aim))-eye.location).to_track_quat("-Z","Y").to_euler()
camera.lens=91 if aim>110 else 108
lamp("肩峰",(-71,34,268),238,126,46,(.86,.91,1.),(0,0,127))
lamp("棚顶",(-88,-38,330),438,27,182,(.95,.884,.83),(0,0,136))
lamp("右轮廓",(48,-124,187),649,38,243,(.34,.73,1.),(0,0,128))
lamp("左轮廓",(28,139,148),360,18,219,(1.,.76,.59),(0,0,131))
lamp("面部",(-140,128,177),221,22,215,(.85,.92,1.),(0,0,159))
lamp("侧翼",(-172,-108,156),174,42,272,(1.,.93,.86),(0,0,158))
lamp("底板",(-99,0,-26),120,182,42,(.72,.76,.87),(0,0,51))
lamp("前向细条",(-223,4,87),66,181,8,(.665,.82,1.),(0,0,149))
lamp("机位",(-311,25,136),96,193,81,(.83,.844,.99),(0,0,119))
scene.render.image_settings.file_format="PNG"
if studio:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from tide_studio import setup
    setup(scene, suit, eye, dest)
else:
    scene.render.filepath=str(dest/"检修近景.png")
    bpy.ops.render.render(write_still=True)
