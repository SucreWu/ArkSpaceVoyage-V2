"""原生场景渲染，便于逐件检查装甲、工作台和灯带。游戏验收另用 UE 实拍。"""
import os
from pathlib import Path
from mathutils import Vector
import bpy

art=Path(os.environ["ROOM_ART"])
out=Path(os.environ["ROOM_SAVE"])/os.environ.get("ROOM_RENDER","Blender01")
out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(art/"SuspendedRooms.blend"),load_ui=False)
keys={"Suit":"机甲实验室","Gym":"健身房","Med":"医疗室","Command":"作战指挥室","Watch":"值班室与生态室",
      "Garden":"值班室与生态室","Rig":"机甲实验室","Vista":"悬海观测室"}
for key in os.getenv("ROOM_VIEWS","Suit").split(","):
    scene=bpy.data.scenes[keys[key]]
    bpy.context.window.scene=scene
    if os.getenv("ROOM_FOV"):
        from math import radians
        scene.camera.data.angle=radians(float(os.environ["ROOM_FOV"]))
    if key=="Garden":
        scene.camera.location=(89,0,162)
    if key=="Rig":
        scene.camera.location=(-27,87,136)
        scene.camera.rotation_euler=Vector((1,0,-.073)).to_track_quat("-Z","Y").to_euler()
    scene.render.resolution_x=int(os.environ.get("ROOM_PIXELS","960"))
    scene.render.resolution_y=int(scene.render.resolution_x*9/16)
    scene.render.resolution_percentage=100
    scene.cycles.samples=int(os.environ.get("ROOM_SPP","6"))
    scene.cycles.max_bounces=3
    scene.cycles.use_denoising=True
    scene.render.filepath=str(out/(key+".png"))
    scene.view_settings.exposure=float(os.environ.get("ROOM_EV","-1"))
    bpy.ops.render.render(write_still=True,scene=scene.name)
