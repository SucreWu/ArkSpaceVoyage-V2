"""重导移动近环 GLB，输出穿行入口和断面取景位的并排实渲。"""

import json
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


OUT = Path(__file__).resolve().parent
route = json.loads((OUT / "K09_Route.json").read_text(encoding="utf-8"))


def blender(coordinates):
    x, y, z = coordinates
    return Vector((x, -z, y))


def place(obj, position, direction):
    obj.location = position
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(OUT / route["field"]))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.world = bpy.data.worlds.new("深空背景")
scene.world.color = (0.001, 0.001, 0.002)
scene.render.resolution_x, scene.render.resolution_y = 800, 520
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = "RGB"
camera = bpy.data.objects.new("取景镜头", bpy.data.cameras.new("取景镜头"))
scene.collection.objects.link(camera)
scene.camera = camera
sun = bpy.data.objects.new("归档主日光", bpy.data.lights.new("归档主日光", "SUN"))
scene.collection.objects.link(sun)
sun.data.energy = 3.25
sun.data.color = (1, 0.94, 0.86)
place(sun, (0, 0, 0), -blender(route["lighting"]["toward_sun_gltf"]))
fill = bpy.data.objects.new("观察机前灯", bpy.data.lights.new("观察机前灯", "AREA"))
scene.collection.objects.link(fill)
fill.data.energy, fill.data.shape, fill.data.size = 18, "DISK", 0.22
waypoints = {p["id"]: blender(p["center_gltf_m"]) for p in route["waypoints"]}
photo = route["camera"]
views = [(waypoints["Approach"], (waypoints["GateMid"] - waypoints["Approach"]).normalized(), 26),
         (blender(photo["gltf_m"]), blender(photo["forward_gltf"]), 32)]
with tempfile.TemporaryDirectory(dir=OUT) as temp:
    renders = []
    for index, (position, forward, focal_length) in enumerate(views):
        camera.data.lens = focal_length
        place(camera, position, forward)
        place(fill, position, forward)
        scene.render.filepath = str(Path(temp) / f"{index}.png")
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath)
        pixels = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(pixels)
        renders.append(pixels.reshape((image.size[1], image.size[0], 4)))
    separator = np.empty((scene.render.resolution_y, 6, 4), dtype=np.float32)
    separator[:] = [0.16, 0.16, 0.16, 1.0]
    merged = np.concatenate((renders[0], separator, renders[1]), axis=1)
    output = bpy.data.images.new("穿行入口与缝外断面", width=merged.shape[1], height=merged.shape[0], alpha=False)
    output.pixels.foreach_set(merged.flatten())
    output.filepath_raw = str(OUT / "K09_穿行与断面取景.png")
    output.file_format = "PNG"
    output.save()
