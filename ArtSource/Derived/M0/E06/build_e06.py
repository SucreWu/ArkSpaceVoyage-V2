"""从月球、地球和 E06 母源派生移动样段，重新导入成品并核验横移路线。"""

import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
BODIES = ROOT / "核心资产/天体"
MOON = BODIES / "S05-月球/S05-月球.blend"
EARTH = BODIES / "S04-地球/S04-地球.blend"
ENV = ROOT / "核心资产/宇宙空间场景/E06-月球表面与火星峡谷/E06-月球表面与火星峡谷.blend"
UP = Vector((0, 0, 1))
EARTH_RADIUS_DEG = 0.95
PROBE_RADIUS_M = 1.0
PADDING_M = 0.5
SAMPLES = 161
DISC_RINGS = ((0, 1), (0.5, 16), (1, 32))
ROUTE_LENGTH_M = 4.2


def source_block(path, kind, name):
    with bpy.data.libraries.load(str(path), link=False) as (available, requested):
        if name not in getattr(available, kind):
            raise ValueError(f"母源缺少数据块：{name}")
        setattr(requested, kind, [name])
    return getattr(requested, kind)[0]


def point(value):
    return [round(float(n), 8) for n in value]


def ue(value, scale=1):
    return point((scale * value.x, -scale * value.y, scale * value.z))


def mobile_image(source, width, height, folder, filename):
    source.scale(width, height)
    source.file_format = "JPEG"
    source.filepath_raw = str(folder / filename)
    source.save()
    image = bpy.data.images.load(source.filepath_raw, check_existing=False)
    image.pack()
    return image


def material(name, color, image=None, emission=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = 0.95
    if image:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        mat.node_tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        if emission:
            mat.node_tree.links.new(tex.outputs["Color"], shader.inputs["Emission Color"])
            shader.inputs["Emission Strength"].default_value = emission
    return mat


def decimate(obj, ratio):
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("移动网格减面", "DECIMATE")
    mod.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=mod.name)
    tri = obj.modifiers.new("三角化", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri.name)


def mesh_copy(source, name):
    obj = bpy.data.objects.new(name, source.data.copy())
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.clear()
    return obj


def export_objects(filename, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    result = bpy.ops.export_scene.gltf(
        filepath=str(OUT / filename), export_format="GLB", use_selection=True, use_active_scene=True,
        export_extras=True, export_yup=True, export_cameras=False,
        export_lights=False, export_animations=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"导出未完成：{filename}")


def import_objects(filename):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / filename), import_pack_images=True)
    return [obj for obj in set(bpy.data.objects) - before if obj.type == "MESH"]


def tree_for(obj):
    verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return BVHTree.FromPolygons(verts, [tuple(p.vertices) for p in obj.data.polygons])


def make_assets(folder):
    bpy.ops.wm.open_mainfile(filepath=str(MOON), load_ui=False)
    near = next(s for s in bpy.data.scenes if s.name.startswith("04"))
    rock_src = next(o for o in near.objects if "阿波罗 12" in o.name)
    soil_src = next(o for o in near.objects if "月壤与单块" in o.name)
    direction = source_block(ENV, "objects", "远方参照｜S04.001").location.normalized()
    horizontal = Vector((direction.x, direction.y, 0)).normalized()
    lateral = UP.cross(horizontal).normalized()
    scene = bpy.data.scenes.new("月面米制横移航段")
    bpy.context.window.scene = scene
    rock = mesh_copy(rock_src, "E06_Ridge")
    rock_image = mobile_image(bpy.data.images["12019-0.jpg"], 1024, 1024, folder, "basalt.jpg")
    rock.data.materials.append(material("E06_Basalt", (0.15, 0.14, 0.13), rock_image))
    original = np.array([tuple(v.co) for v in rock.data.vertices])
    lo, hi = original.min(axis=0), original.max(axis=0)
    for vertex, xyz in zip(rock.data.vertices, (original - lo) / (hi - lo)):
        vertex.co = lateral * ((xyz[0] - 0.5) * 8) + horizontal * ((xyz[1] - 0.5) * 5) + UP * (xyz[2] * 14 - 0.15)
    # 横向、朝地平投影、朝上组成左手基，反转绕序以保留真实外表面。
    rock.data.flip_normals()
    for face in rock.data.polygons:
        face.use_smooth = True
    decimate(rock, 0.085)
    soil = mesh_copy(soil_src, "E06_Regolith")
    for vertex in soil.data.vertices:
        vertex.co.z *= 0.25
    uv = soil.data.uv_layers.active or soil.data.uv_layers.new(name="月面展开")
    for loop in soil.data.loops:
        v = soil.data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((v.x + 12) / 24, (v.y + 7) / 23)
    soil_image = mobile_image(bpy.data.images["stone_ground.jpg"], 1024, 1024, folder, "regolith.jpg")
    soil.data.materials.append(material("E06_Regolith", (0.20, 0.18, 0.16), soil_image))
    decimate(soil, 0.045)
    export_objects("E06_Ridge.glb", [rock, soil])

    trace = mesh_copy(rock, "E06_RidgeTrace")
    ground = mesh_copy(soil, "E06_GroundSweep")
    # 谜题射线要贴合可见岩棱，不对这个已经是移动档的轮廓做二次减面。
    for uv_layer in list(trace.data.uv_layers):
        trace.data.uv_layers.remove(uv_layer)
    decimate(ground, 0.3)
    export_objects("E06_Collision.glb", [trace, ground])

    surface = source_block(EARTH, "images", "surface.jpg")
    clouds = source_block(EARTH, "images", "cloud.jpg")
    surface.scale(1024, 512)
    clouds.scale(1024, 512)
    size = 1024 * 512 * 4
    base, cover = np.empty(size, dtype=np.float32), np.empty(size, dtype=np.float32)
    surface.pixels.foreach_get(base)
    clouds.pixels.foreach_get(cover)
    base = base.reshape(-1, 4)
    alpha = np.clip(cover.reshape(-1, 4)[:, :3].mean(axis=1, keepdims=True), 0, 1) ** 0.65
    base[:, :3] = base[:, :3] * (1 - alpha) + 0.82 * alpha
    surface.pixels.foreach_set(base.ravel())
    globe = mobile_image(surface, 1024, 512, folder, "earth.jpg")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1)
    earth = bpy.context.object
    earth.name = "E06_EarthDisc"
    for poly in earth.data.polygons:
        poly.use_smooth = True
    earth.data.materials.append(material("E06_EarthSurface", (0.2, 0.3, 0.5), globe, emission=0.85))
    export_objects("E06_Earth.glb", [earth])
    return direction, horizontal, lateral


def inspect_route(direction, horizontal, lateral):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    visuals = import_objects("E06_Ridge.glb")
    collisions = import_objects("E06_Collision.glb")
    meshes = {obj.name: obj for obj in visuals + collisions}
    if set(meshes) != {"E06_Ridge", "E06_Regolith", "E06_RidgeTrace", "E06_GroundSweep"}:
        raise ValueError("派生 GLB 含有未预期的对象或缺少必要对象")
    trees = {key: tree_for(obj) for key, obj in meshes.items()}
    for obj in collisions:
        obj.hide_render = True
    start = -3.9 * horizontal + 2 * UP
    end = start + ROUTE_LENGTH_M * lateral
    disc = []
    vertical = lateral.cross(direction).normalized()
    for fraction, count in DISC_RINGS:
        for j in range(count):
            theta = math.tau * j / count
            offset = lateral * math.cos(theta) + vertical * math.sin(theta)
            disc.append((direction + offset * math.tan(math.radians(fraction * EARTH_RADIUS_DEG))).normalized())
    samples = []
    minimum = {key: math.inf for key in trees}
    for i in range(SAMPLES):
        dist = ROUTE_LENGTH_M * i / (SAMPLES - 1)
        center = start + dist * lateral
        clear = {}
        for name, bvh in trees.items():
            minimum[name] = min(minimum[name], bvh.find_nearest(center)[3])
            if name in ("E06_Ridge", "E06_RidgeTrace"):
                clear[name] = sum(bvh.ray_cast(center, ray, 200)[0] is None for ray in disc)
        samples.append({"travel_m": round(dist, 5), "visible_samples": clear["E06_Ridge"],
                        "trace_samples": clear["E06_RidgeTrace"]})
    half_step = ROUTE_LENGTH_M / (2 * (SAMPLES - 1))
    bound = min(minimum.values()) - half_step
    if bound < PROBE_RADIUS_M + PADDING_M:
        raise ValueError(f"路径净空不足：{bound:.3f} 米")
    if any(samples[0][name] != 0 or samples[-1][name] != len(disc)
           for name in ("visible_samples", "trace_samples")):
        raise ValueError("实际网格与遮挡代理未同时通过起点遮挡和终点显露判定")
    if not any(0 < row["visible_samples"] < len(disc) for row in samples):
        raise ValueError("横移路径未采到部分显露")
    if any(row["visible_samples"] != row["trace_samples"] for row in samples):
        raise ValueError("横移中实际可见盘面与采样碰撞轮廓不一致")
    report = {
        "units": "米，Blender 局部东/北/上；GLB 使用正 Y 向上，自动换轴",
        "source": {"blender": bpy.app.version_string, "ridge": "S05 场景04，Apollo 12019-0 的摄影测量轮廓与照片纹理，派生拉伸为 8 × 5 × 14 米艺术重建岩棱",
                   "ground": "同一场景的月壤接触面，竖向起伏缩至四分之一", "earth": "E06 移动1原 S04 远景实例方向与 1.9° 盘径，盘面采用 S04 母源地表和云纹理"},
        "earth_direction_enu": point(direction), "earth_angular_diameter_deg": 2 * EARTH_RADIUS_DEG,
        "earth_altitude_deg": round(math.degrees(math.asin(direction.z)), 5),
        "earth_azimuth_east_of_north_deg": round(math.degrees(math.atan2(direction.x, direction.y)) % 360, 5),
        "earth_render": {"mesh": "E06_Earth.glb", "unit_radius_m": 1, "preview_distance_m": 1500,
                         "radius_at_distance": "D * tan(0.95°)，天空层球心相对当前镜头跟随该方向"},
        "anchors_enu_m": {"E06_Covered": point(start), "E06_Revealed": point(end),
                          "E06_RidgeOrigin": [0, 0, 0]},
        "anchors_ue_cm": {"E06_Covered": ue(start, 100), "E06_Revealed": ue(end, 100),
                          "E06_RidgeOrigin": [0, 0, 0]},
        "camera_forward_ue": ue(direction),
        "camera_forward_enu": point(direction), "lateral_enu": point(lateral),
        "camera_horizontal_fov_deg": 30, "route_length_m": ROUTE_LENGTH_M,
        "probe_radius_m": PROBE_RADIUS_M, "required_extra_margin_m": PADDING_M,
        "mesh_triangles": {key: len(obj.data.polygons) for key, obj in meshes.items()},
        "minimum_sampled_center_distance_m": {key: round(v, 5) for key, v in minimum.items()},
        "max_distance_to_nearest_sample_m": round(half_step, 7),
        "continuous_clearance_lower_bound_m": round(bound - PROBE_RADIUS_M, 5),
        "earth_disc_ray_count": len(disc), "sample_count": SAMPLES, "samples": samples,
    }
    return report, start, end


def preview(report, start, end, direction, folder):
    earth, = import_objects("E06_Earth.glb")
    earth.rotation_euler = (-direction).to_track_quat("X", "Z").to_euler()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 6
    scene.render.resolution_x, scene.render.resolution_y = 800, 450
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("深空背景")
    scene.world.color = (0, 0, 0)
    cam = bpy.data.objects.new("E06 路线相机", bpy.data.cameras.new("路线视场"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 1900
    cam.data.angle = math.radians(report["camera_horizontal_fov_deg"])
    light = bpy.data.objects.new("月面示意日光", bpy.data.lights.new("平行光", "SUN"))
    light.data.energy = 3.5
    light.rotation_euler = Vector((0.3, -0.8, -0.6)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(light)
    frames = []
    for idx, pos in enumerate([start, end]):
        cam.location = pos
        d = report["earth_render"]["preview_distance_m"]
        earth.location = pos + direction * d
        earth.scale = [d * math.tan(math.radians(EARTH_RADIUS_DEG))] * 3
        frame = folder / f"frame{idx}.png"
        scene.render.filepath = str(frame)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(frame))
        arr = np.empty(800 * 450 * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        frames.append(arr.reshape(450, 800, 4))
    result = bpy.data.images.new("同方向等焦距横移", width=1600, height=450, alpha=False)
    result.pixels.foreach_set(np.concatenate(frames, axis=1).ravel())
    result.filepath_raw = str(OUT / "E06_Parallax.png")
    result.file_format = "PNG"
    result.save()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with TemporaryDirectory(dir=OUT, prefix=".e06-") as scratch:
        temp = Path(scratch)
        sky, course, side = make_assets(temp)
        data, first, last = inspect_route(sky, course, side)
        preview(data, first, last, sky, temp)
        (OUT / "E06_Route.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"月面航段复验通过，连续飞行的机体表面净空至少 {data['continuous_clearance_lower_bound_m']:.3f} 米。")
