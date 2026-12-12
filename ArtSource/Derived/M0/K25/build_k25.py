"""从土卫六母源分别派生局部湖岸和雷达采样层，重导后核验配准。"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


OUT = Path(__file__).resolve().parent
SOURCE = OUT.parents[3] / "核心资产/天体/S15-土卫六/S15-土卫六.blend"
NX, NY = 128, 122


def tree(obj):
    return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


def water_at(bvh, x, y):
    return bvh.ray_cast(Vector((x, y, 3)), Vector((0, 0, -1)), 6)[0] is not None


def replica(source, name, ratio, mat):
    new = bpy.data.objects.new(name, source.data.copy())
    bpy.context.scene.collection.objects.link(new)
    new.matrix_world = source.matrix_world.copy()
    new.data.materials.clear()
    new.data.materials.append(mat)
    bpy.context.view_layer.objects.active = new
    if ratio < 1:
        mod = new.modifiers.new("移动网格减面", "DECIMATE")
        mod.ratio = ratio
        bpy.ops.object.modifier_apply(modifier=mod.name)
    tri = new.modifiers.new("三角化", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri.name)
    return new


def material(name, color, img=None, unlit=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = 0.32 if name == "K25_Liquid" else 0.90
    if img:
        image = nodes.new("ShaderNodeTexImage")
        image.image = img
        if unlit:
            # 直接输出观测假彩色，避免示意太阳方向改变仪器数据。
            emissive = nodes.new("ShaderNodeEmission")
            mat.node_tree.links.new(image.outputs["Color"], emissive.inputs["Color"])
            mat.node_tree.links.new(emissive.outputs[0], nodes["Material Output"].inputs["Surface"])
        else:
            mat.node_tree.links.new(image.outputs["Color"], shader.inputs["Base Color"])
    return mat


def export(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / name), export_format="GLB", use_active_scene=True,
                              use_selection=True, export_yup=True, export_animations=False)


def import_glb(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / name), import_pack_images=True)
    return {obj.name: obj for obj in set(bpy.data.objects) - before if obj.type == "MESH"}


def capture_grid(bvh, x0, y0, width, height):
    return np.array([[water_at(bvh, x0 + width * (i + 0.5) / NX, y0 + height * (j + 0.5) / NY)
                      for i in range(NX)] for j in range(NY)], dtype=bool)


def same_frame(meshes):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    scene.render.resolution_x, scene.render.resolution_y = 640, 610
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    camera = bpy.data.objects.new("湖岸雷达对照相机", bpy.data.cameras.new("同机位"))
    scene.collection.objects.link(camera)
    camera.location = (0, 0, 65)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 66
    scene.camera = camera
    light = bpy.data.objects.new("局部斜光", bpy.data.lights.new("月面示意日光", "SUN"))
    light.data.energy = 2.3
    light.rotation_euler = Vector((1, 1, -1.5)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(light)
    frames = []
    with TemporaryDirectory(dir=OUT, prefix=".k25-") as temp:
        for mode in ("光学", "雷达"):
            for name, obj in meshes.items():
                obj.hide_render = (name == "K25_RadarPlane") != (mode == "雷达")
            scene.render.filepath = str(Path(temp) / (mode + ".png"))
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(scene.render.filepath)
            arr = np.empty(640 * 610 * 4, dtype=np.float32)
            img.pixels.foreach_get(arr)
            frames.append(arr.reshape(610, 640, 4))
    pair = bpy.data.images.new("同机位地表重建与雷达", width=1280, height=610, alpha=False)
    pair.pixels.foreach_set(np.concatenate(frames, axis=1).ravel())
    pair.filepath_raw = str(OUT / "K25_RegisteredViews.png")
    pair.file_format = "PNG"
    pair.save()


bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
local = next(s for s in bpy.data.scenes if s.name.startswith("03 · K25"))
instrument = next(s for s in bpy.data.scenes if s.name.startswith("04 · K25"))
radar_src = instrument.objects["K25 · Cassini 雷达回波采样面"]
water_src = local.objects["K25 · 丽姬亚海液面及分叉水网"]
shore_src = local.objects["K25 · 分叉岸线与岛礁"]
ground_src = local.objects["K25 · 北极陆地起伏"]
radar_texture = bpy.data.images["Cassini SAR · PIA17031 雷达假彩色原图"]
ground_texture = bpy.data.images["Ligeia Mare · 雷达分类派生可见光外观"]
corners = [radar_src.matrix_world @ v.co for v in radar_src.data.vertices]
x0, y0 = (min(p[i] for p in corners) for i in (0, 1))
width, height = max(p.x for p in corners) - x0, max(p.y for p in corners) - y0
canonical = capture_grid(tree(water_src), x0, y0, width, height)
scene = bpy.data.scenes.new("K25 移动局部航区")
bpy.context.window.scene = scene
land = material("K25_Land", (0.32, 0.21, 0.11), ground_texture)
ground = replica(ground_src, "K25_Highland", 0.035, land)
shore = replica(shore_src, "K25_ShoreIslands", 0.21, land)
water = replica(water_src, "K25_WaterMask", 0.045, material("K25_Liquid", (0.016, 0.010, 0.004)))
radar = replica(radar_src, "K25_RadarPlane", 1, material("K25_CassiniSAR", (1, 1, 1), radar_texture, True))
export("K25_Shore.glb", [ground, shore, water])
export("K25_Radar.glb", [radar])

bpy.ops.wm.read_factory_settings(use_empty=True)
objs = {**import_glb("K25_Shore.glb"), **import_glb("K25_Radar.glb")}
assert set(objs) == {"K25_Highland", "K25_ShoreIslands", "K25_WaterMask", "K25_RadarPlane"}, "读回资产节点不符"
wet = capture_grid(tree(objs["K25_WaterMask"]), x0, y0, width, height)
iou = np.logical_and(canonical, wet).sum() / np.logical_or(canonical, wet).sum()
assert iou > 0.99, f"减面后湖面轮廓不匹配：{iou:.5f}"

plane = objs["K25_RadarPlane"]
image = next(n.image for n in plane.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
iw, ih = image.size
pixels = np.empty(iw * ih * 4, dtype=np.float32)
image.pixels.foreach_get(pixels)
rgb = pixels.reshape(ih, iw, 4)[:, :, :3]
# 雷达图与局部湖面的共同投影按 UV 四角验证，避免交换上下或镜像。
mesh = plane.data
for lp in mesh.loops:
    v = plane.matrix_world @ mesh.vertices[lp.vertex_index].co
    u, w = mesh.uv_layers.active.data[lp.index].uv
    assert abs(u - (v.x - x0) / width) < 1e-5 and abs(w - (v.y - y0) / height) < 1e-5, "雷达纹理与局部场景 UV 翻转"
sx = ((np.arange(NX) + 0.5) * iw / NX).astype(int)
sy = ((np.arange(NY) + 0.5) * ih / NY).astype(int)
linear = rgb[np.ix_(sy, sx)] @ np.array([0.2126, 0.7152, 0.0722])
# 图缘的黑色无数据区不能算作正常陆地区，排除近零像元后比较回波亮度。
has_data = rgb[np.ix_(sy, sx)].max(axis=2) > 0.001
wet_median = float(np.median(linear[wet & has_data]))
dry_median = float(np.median(linear[(~wet) & has_data]))
assert dry_median > 2 * wet_median, "读回雷达层未能区分湖面与周围较亮回波"

# 选取三个相距足够远的相邻水陆格，指定可在顶视机位复测的岸线取证点。
pairs = []
for target_x, target_y in [(0.56, 0.82), (0.78, 0.63), (0.43, 0.31)]:
    candidates = []
    for j in range(1, NY - 1):
        for i in range(1, NX - 1):
            if not wet[j, i] or not has_data[j, i]:
                continue
            for dj, di in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                jj, ii = j + dj, i + di
                if wet[jj, ii] or not has_data[jj, ii] or linear[jj, ii] < 2 * linear[j, i]:
                    continue
                priority = (i / NX - target_x)**2 + (j / NY - target_y)**2
                candidates.append((priority, j, i, jj, ii))
    _, j, i, jj, ii = min(candidates)
    def record(jj, ii):
        return {"uv": [round((ii + 0.5) / NX, 7), round((jj + 0.5) / NY, 7)],
                "radar_xy": [round(x0 + (ii + 0.5) * width / NX, 5), round(y0 + (jj + 0.5) * height / NY, 5)],
                "linear_luminance": round(float(linear[jj, ii]), 6)}
    pairs.append({"water": record(j, i), "shore": record(jj, ii)})
info = {
    "source": "S15 母源场景03的局部湖面、岛礁与岸线，场景04的 Cassini PIA17031 原始取景采样面",
    "units": "母源独立展示尺度；此处 1 GLB 单位为 1 局部布景米，真实湖盆的地理尺度须另行定标",
    "triangles": {key: len(o.data.polygons) for key, o in objs.items()},
    "registered_frame": {"blender_camera": [0, 0, 65], "camera_forward": [0, 0, -1],
                         "camera_up": [0, 1, 0], "orthographic_width": 66,
                         "radar_xy_min": [x0, y0], "radar_xy_size": [width, height],
                         "uv_origin": "局部 XY 最小角，UV 向东和向上增加", "image_wh": [iw, ih]},
    "checks": {"grid_wh": [NX, NY], "source_to_readback_water_iou": round(iou, 7),
               "water_median": round(wet_median, 6), "land_median": round(dry_median, 6),
               "luminance": "重导假彩色 JPG/PNG 的线性亮度，属于显示量，无雷达后向散射系数含义"},
    "shore_control_pairs": pairs,
}
(OUT / "K25_Registration.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
same_frame(objs)
print(f"湖面重导轮廓交并比 {iou:.5f}，仪器图水面亮度中位数 {wet_median:.4f}，陆地 {dry_median:.4f}。")
