"""重新载入检修转台，检查网格、打包纹理与整圈取景，可按需要输出旋转序列。"""
import hashlib
import json
import os
from pathlib import Path

import bpy
import numpy as np

base = Path(os.environ["ROOM_ART"])
studio = Path(os.environ["ROOM_STUDIO_FILE"])
dest = Path(os.environ["ROOM_SAVE"]) / os.environ.get("ROOM_SPIN", "Spin01")
dest.mkdir(exist_ok=False)
parts = ("SM_CR_Rig", "SM_CR_Turntable")


def shape(data):
    # 比对建模位置、面拓扑、三组 UV 和材质，防止单独展示时误用另一套模型。
    data.calc_loop_triangles()
    visible = np.empty(len(data.vertices) * 3, dtype=np.float32)
    data.vertices.foreach_get("co", visible)
    index = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get("vertex_index", index)
    uv = np.empty(len(data.loops) * 2, dtype=np.float32)
    total = hashlib.sha256(visible.tobytes() + index.tobytes())
    for layer in data.uv_layers:
        layer.data.foreach_get("uv", uv)
        total.update(uv.tobytes())
    total.update(data.materials[0].name.encode("utf8"))
    return {"摘要": total.hexdigest(), "三角形": len(data.loop_triangles),
            "网格点": len(data.vertices), "UV": len(data.uv_layers), "材质": data.materials[0].name}


bpy.ops.wm.open_mainfile(filepath=str(base / "SuspendedRooms.blend"), load_ui=False)
reference = {name: shape(bpy.data.meshes[name]) for name in parts}
bpy.ops.wm.open_mainfile(filepath=str(studio), load_ui=False)
scene = bpy.context.scene
rig = bpy.data.objects["潮卫 · 主装甲"]
stand = bpy.data.objects["检修托台"]
assert rig.parent == stand.parent and rig.parent is not None
assert len(bpy.data.scenes) == 1 and not bpy.data.libraries
assert all(shape(bpy.data.meshes[name]) == reference[name] for name in parts)
packed = [im for im in bpy.data.images if im.source == "FILE"]
assert len(packed) >= 3 and all(im.packed_file for im in packed)
assert scene.frame_end == 192 and scene.render.fps == 24
for obj in (rig, stand):
    assert obj.location.length < .001 and obj.rotation_euler.to_quaternion().angle < .001
assert abs(rig.dimensions.z - 209.3) < .01
p = scene.camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=800, y=1000)
view = p @ scene.camera.matrix_world.inverted()
vertices = []
for obj in (rig, stand):
    array = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", array)
    vertices.append(array.reshape(-1, 3))
points = np.vstack(vertices)
points = np.column_stack((points, np.ones(len(points), dtype=np.float32)))
bound = 0.
for i in range(1, scene.frame_end + 1):
    scene.frame_set(i)
    angle = np.degrees(rig.parent.rotation_euler[2])
    assert abs(angle + 22.5 + (i - 1) * 1.875) < .001
    projected = points @ np.array(view @ rig.matrix_world, dtype=np.float32).T
    assert np.min(projected[:, 3]) > 0.
    bound = max(bound, float(np.max(np.abs(projected[:, :2] / projected[:, 3:4]))))
assert bound < .96
result = {"通过": True, "模型": reference, "内嵌纹理": [im.name for im in packed], "帧数": scene.frame_end,
          "每秒帧数": scene.render.fps, "最小留白比例": round((1. - bound) * .5, 5)}
(dest / "转台核验.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf8")
print("检修台全程取景复核通过", result, flush=True)
if os.getenv("ROOM_MOVIE") == "1":
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(os.getenv("ROOM_CORES", "12"))
    scene.render.resolution_x = int(os.getenv("ROOM_PIXELS", "864"))
    scene.render.resolution_y = int(scene.render.resolution_x * 1.25)
    scene.cycles.samples = int(os.getenv("ROOM_SPP", "14"))
    scene.cycles.use_animated_seed = False
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 12
    scene.render.filepath = str(dest / "Tide_")
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)
