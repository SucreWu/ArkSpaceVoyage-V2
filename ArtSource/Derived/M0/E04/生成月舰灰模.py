"""从归档月舰巡航姿态派生高质量移动端巡航外壳（统一冷峻深炭缎面石墨金属质感，清晰呈现暖金生态长廊、青铜拱肋、林木与推进光效，彻底消除斑块与透明排序破面）。"""

import json
import math
import os
import struct
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree


BASE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("ARK_HULL_OUT", BASE))
SOURCE = Path(os.environ.get("ARK_HULL_SOURCE", BASE.parents[3] / "ArtSource/Blender/Vehicles/V01/月舰_V8.blend"))
FILE = "V7_CruiseHull.glb"
CAST_ORIGIN = Vector((0, 200, 7.8))
CAST_DIR = Vector((0, -1, 0))

BUDGETS = {
    "承力壳": 4250,
    "装甲": 15000,
    "走廊": 9000,
    "推进": 7800,
    "热控": 6800,
}

PART_IDS = {
    "承力壳": "V7_LoadHull",
    "装甲": "V7_Armor",
    "走廊": "V7_Corridor",
    "推进": "V7_Thrusters",
    "热控": "V7_Thermal",
    "栈桥": "V7_Gangways",
    "接口": "V7_Dock06",
}

# 面向 Android Mobile Forward 调校的航天缎面石墨复合材质：
# 船壳各板块保持克制的冷灰石墨微差（杜绝黑白斑马条纹与亮棕迷彩），金属度 0.42~0.55 确保在移动端无实时光追时依然呈现饱满顺滑的体积明暗。
PBR_SPECS = {
    "MI_V7_LoadHull": {
        "color": (0.019, 0.024, 0.032),
        "metallic": 0.30,
        "roughness": 0.57,
    },
    "MI_V7_DarkGraphite": {
        "color": (0.067, 0.080, 0.100),
        "metallic": 0.48,
        "roughness": 0.42,
    },
    "MI_V7_Graphite": {
        "color": (0.105, 0.124, 0.148),
        "metallic": 0.44,
        "roughness": 0.36,
    },
    "MI_V7_HullSteel": {
        "color": (0.130, 0.147, 0.166),
        "metallic": 0.52,
        "roughness": 0.35,
    },
    "MI_V7_HullWarm": {
        "color": (0.113, 0.105, 0.096),
        "metallic": 0.48,
        "roughness": 0.38,
    },
    "MI_V7_Titanium": {
        "color": (0.195, 0.210, 0.228),
        "metallic": 0.68,
        "roughness": 0.30,
    },
    "MI_V7_Chrome": {
        "color": (0.72, 0.75, 0.80),
        "metallic": 0.85,
        "roughness": 0.18,
    },
    "MI_V7_Bronze": {
        "color": (0.34, 0.24, 0.14),
        "metallic": 0.65,
        "roughness": 0.30,
    },
    "MI_V7_Greenery": {
        "color": (0.065, 0.156, 0.074),
        "metallic": 0.02,
        "roughness": 0.68,
        "emission": (0.07, 0.15, 0.065),
        "emission_strength": 0.30,
    },
    "MI_V7_WarmLight": {
        "color": (1.0, 0.74, 0.34),
        "metallic": 0.05,
        "roughness": 0.22,
        "emission": (1.0, 0.66, 0.24),
        "emission_strength": 2.4,
    },
    "MI_V7_EngineCore": {
        "color": (1.0, 0.60, 0.18),
        "metallic": 0.05,
        "roughness": 0.18,
        "emission": (1.0, 0.42, 0.085),
        "emission_strength": 5.2,
    },
    "MI_V7_CoolLight": {
        "color": (0.84, 0.95, 1.0),
        "metallic": 0.05,
        "roughness": 0.18,
        "emission": (0.82, 0.94, 1.0),
        "emission_strength": 5.2,
    },
    "MI_V7_NavRed": {
        "color": (0.95, 0.16, 0.06),
        "metallic": 0.02,
        "roughness": 0.25,
        "emission": (0.95, 0.16, 0.06),
        "emission_strength": 4.5,
    },
    "MI_V7_NavGreen": {
        "color": (0.18, 0.85, 0.54),
        "metallic": 0.02,
        "roughness": 0.25,
        "emission": (0.20, 0.88, 0.56),
        "emission_strength": 4.2,
    },
    "MI_V8_Glazing": {
        "color": (0.185, 0.175, 0.152),
        "metallic": 0.27,
        "roughness": 0.23,
        "emission": (0.15, 0.135, 0.103),
        "emission_strength": 0.22,
    },
}


def part(obj):
    name = obj.name
    col = obj.users_collection[0].name
    if "编织冷却" in name:
        return None
    if "对接栈桥" in col:
        return "接口" if "06 号" in name else "栈桥"
    if "承力壳" in name:
        return "承力壳"
    if "分舱装甲" in name:
        return "装甲"
    if "生态" in name or "生态" in col:
        return "走廊"
    if "推进" in col:
        return "推进"
    return "热控"


def palette(material_name):
    if "釉面舷窗" in material_name:
        return "MI_V8_Glazing"
    if "左位识别" in material_name:
        return "MI_V7_NavRed"
    if "右位识别" in material_name:
        return "MI_V7_NavGreen"
    if "预热核心" in material_name:
        return "MI_V7_EngineCore"
    if any(k in material_name for k in ("暖白", "琥珀")):
        return "MI_V7_WarmLight"
    if "冷白" in material_name:
        return "MI_V7_CoolLight"
    if any(k in material_name for k in ("常绿", "橄榄", "草甸", "银叶", "树皮")):
        return "MI_V7_Greenery"
    if "活塞杆" in material_name or "银钛" in material_name:
        return "MI_V7_Chrome"
    if "暗青铜补板" in material_name:
        return "MI_V7_HullWarm"
    if "冷灰钛甲" in material_name or "接边" in material_name:
        return "MI_V7_HullSteel"
    if any(k in material_name for k in ("拱肋", "推杆缸体", "汇流钛铜", "加速环")):
        return "MI_V7_Bronze"
    if any(k in material_name for k in ("滑轨", "倒角外框", "耐热喷口", "制动喷管", "齐平暗钛")):
        return "MI_V7_Titanium"
    if any(k in material_name for k in ("密封", "暗腔", "暗底", "底板")):
        return "MI_V7_LoadHull"
    if any(k in material_name for k in ("深炭", "碳陶", "百叶", "机匣", "烟钛")):
        return "MI_V7_DarkGraphite"
    return "MI_V7_Graphite"


def limits(points):
    values = np.asarray(points)
    return values.min(axis=0), values.max(axis=0)


def rounded(values):
    return [round(float(v), 5) for v in values]


def window_reflections(mesh, points):
    # 每个四边形沿舱长方向截出窄带，保留玻璃拱顶曲率和可见的舱内空间。全舰共用一个不透明材质。
    vertices, faces = [], []
    for poly in mesh.polygons:
        material = mesh.materials[poly.material_index] if poly.material_index < len(mesh.materials) else None
        if not material or "玻璃" not in material.name or len(poly.vertices) != 4:
            continue
        a, b, c, d = (points[i] for i in poly.vertices)
        # 把宽边作为窗格纵向，兼容不同舱的绕序。
        if (b - a).length_squared < (d - a).length_squared:
            a, b, c, d = b, c, d, a
        start = len(vertices)
        vertices.extend((a.lerp(b, 0.16), a.lerp(b, 0.31), d.lerp(c, 0.31), d.lerp(c, 0.16)))
        faces.append((start, start + 1, start + 2, start + 3))
    return vertices, faces


def smooth_armor_normals(mesh):
    # 平滑相邻装甲板的大曲面受光，保留急折、板缝侧壁和肩甲边缘。
    normals = [v.normal.copy().normalized() for v in mesh.vertices]
    tree = KDTree(len(mesh.vertices))
    for v in mesh.vertices:
        tree.insert(v.co, v.index)
    tree.balance()
    result = []
    radius = 4.0
    for v, normal in zip(mesh.vertices, normals):
        total = normal.copy()
        for _, index, distance in tree.find_range(v.co, radius):
            dot = normal.dot(normals[index])
            if dot > 0.83:
                total += normals[index] * ((1.0 - distance / radius) * dot)
        result.append(total.normalized())
    mesh.normals_split_custom_set_from_vertices(result)


def gltf(v):
    return rounded((v[0], v[2], -v[1]))


def build_materials():
    materials = []
    for mat_id, spec in PBR_SPECS.items():
        mat = bpy.data.materials.new(mat_id)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*spec["color"], 1.0)
        bsdf.inputs["Metallic"].default_value = spec["metallic"]
        bsdf.inputs["Roughness"].default_value = spec["roughness"]
        if "emission" in spec:
            bsdf.inputs["Emission Color"].default_value = (*spec["emission"], 1.0)
            bsdf.inputs["Emission Strength"].default_value = spec["emission_strength"]
        materials.append(mat)
    return materials


def make_clean_mesh_obj(dst, obj_name, vertices, faces, mats, smooths, materials, budget=None, dock_fix=None):
    mesh = bpy.data.meshes.new(obj_name)
    mesh.from_pydata(vertices, [], faces)
    for material in materials:
        mesh.materials.append(material)
    mesh.polygons.foreach_set("material_index", mats)
    mesh.polygons.foreach_set("use_smooth", smooths)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0005)
    bm.normal_update()
    sharp_cos = math.cos(math.radians(34.0))
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            f0, f1 = edge.link_faces
            edge.smooth = (f0.material_index == f1.material_index and f0.normal.dot(f1.normal) >= sharp_cos)
    if dock_fix is not None:
        dock, normal = dock_fix
        for face in bm.faces:
            if face.normal.dot(normal) < -0.999 and all(abs((v.co - dock).dot(normal)) < 0.001 for v in face.verts):
                face.normal_flip()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(obj_name, mesh)
    dst.collection.objects.link(obj)

    if budget is not None and len(mesh.polygons) > budget:
        mod = obj.modifiers.new("保边减面", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        # 密集散热鳍片在远景占比很小，为独立走廊和主机肩部保留移动端面数。
        minimum = 0.045 if obj_name in (PART_IDS["热控"], PART_IDS["承力壳"]) else 0.08
        mod.ratio = max(minimum, min(1.0, budget / len(mesh.polygons)))
        mod.delimit = {"MATERIAL"}

    split = obj.modifiers.new("固化硬边", "EDGE_SPLIT")
    split.use_edge_angle = True
    split.split_angle = math.radians(35.0)
    split.use_edge_sharp = True
    return obj


def main(folder):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    ctrl = next(o for o in scene.objects if "主机矢量瓣展开度" in o)
    controls = [float(ctrl["主机矢量瓣展开度"]), float(ctrl["前向反推舱门开合"])]
    assert np.allclose(controls, [0.65, 0.0])
    ok, dock, normal, _, dock_obj, _ = scene.ray_cast(graph, CAST_ORIGIN, CAST_DIR, distance=350)
    assert ok and "06 号气闸联桥" in dock_obj.name and normal.y > 0.999
    dock_name = dock_obj.name

    groups = {}
    corridor_pieces = []
    window_bays = 0
    original = []
    mat_names = list(PBR_SPECS.keys())
    indices = {key: i for i, key in enumerate(mat_names)}

    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        ev = obj.evaluated_get(graph)
        mesh = ev.data
        points = [ev.matrix_world @ v.co for v in mesh.vertices]
        used_verts = {i for polygon in mesh.polygons for i in polygon.vertices}
        original.extend(points[i] for i in used_verts)
        group_name = part(obj)
        if group_name is None:
            continue
        is_foliage = "种植层" in obj.name
        if group_name == "走廊":
            glass_verts, glass_faces = window_reflections(mesh, points)
            if glass_faces:
                window_bays += 1
                corridor_pieces.append(("窗面反光", 1.0, glass_verts, glass_faces,
                                        [indices["MI_V8_Glazing"]] * len(glass_faces), [True] * len(glass_faces)))
            # 树木、拱肋各自减面，保留树冠轮廓和舱室间隙。
            p_verts, p_faces, p_mats, p_smooths = list(points), [], [], []
            mesh.calc_loop_triangles()
            for face in mesh.loop_triangles:
                mat_slot = mesh.materials[face.material_index] if face.material_index < len(mesh.materials) else None
                if mat_slot and "玻璃" in mat_slot.name:
                    continue
                mat_key = palette(mat_slot.name if mat_slot else "")
                p_faces.append(tuple(face.vertices))
                p_mats.append(indices[mat_key])
                p_smooths.append(bool(face.use_smooth))
            if p_faces:
                corridor_pieces.append((obj.name, 0.17 if is_foliage else 0.25,
                                        p_verts, p_faces, p_mats, p_smooths))
            continue
        vertices, faces, mats, smooths = groups.setdefault(group_name, ([], [], [], []))
        offset = len(vertices)
        vertices.extend(points)
        mesh.calc_loop_triangles()
        for face in mesh.loop_triangles:
            mat_slot = mesh.materials[face.material_index] if face.material_index < len(mesh.materials) else None
            if mat_slot and "玻璃" in mat_slot.name:
                continue
            mat_key = palette(mat_slot.name if mat_slot else "")
            faces.append(tuple(offset + i for i in face.vertices))
            mats.append(indices[mat_key])
            smooths.append(bool(face.use_smooth))

    original_low, original_high = limits(original)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dst = bpy.context.scene
    materials = build_materials()

    for name, (vertices, faces, mats, smooths) in groups.items():
        dock_fix = (dock, normal) if name == "接口" else None
        make_clean_mesh_obj(
            dst, PART_IDS[name], vertices, faces, mats, smooths, materials,
            budget=BUDGETS.get(name), dock_fix=dock_fix,
        )

    assert window_bays == 18, f"原舰十八段生态玻璃窗收集异常：{window_bays}"
    corr_objs = []
    for idx, (_, ratio, p_verts, p_faces, p_mats, p_smooths) in enumerate(corridor_pieces):
        target_budget = None if len(p_faces) < 280 or ratio >= 1 else max(220, int(len(p_faces) * ratio))
        c_obj = make_clean_mesh_obj(
            dst, f"V7_CorrTmp_{idx}", p_verts, p_faces, p_mats, p_smooths, materials, budget=target_budget
        )
        corr_objs.append(c_obj)

    bpy.context.view_layer.update()
    for obj in list(dst.objects):
        for mod in list(obj.modifiers):
            with bpy.context.temp_override(object=obj):
                bpy.ops.object.modifier_apply(modifier=mod.name)

    if corr_objs:
        base_corr = corr_objs[0]
        base_corr.name = "V7_Corridor"
        if len(corr_objs) > 1:
            with bpy.context.temp_override(active_object=base_corr, selected_editable_objects=corr_objs):
                bpy.ops.object.join()

    for obj in dst.objects:
        if obj.name == "V7_Corridor":
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bad = [f for f in bm.faces if f.calc_area() > 60.0]
            if bad:
                bmesh.ops.delete(bm, geom=bad, context="FACES")
                bm.to_mesh(obj.data)
            bm.free()

    all_points = [
        obj.data.vertices[i].co
        for obj in dst.objects
        for i in {i for polygon in obj.data.polygons for i in polygon.vertices}
    ]
    approx_lo, approx_hi = limits(all_points)
    for obj in dst.objects:
        if obj.name == "V7_Dock06":
            continue
        for vert in obj.data.vertices:
            pos = vert.co
            for axis in range(3):
                limit = approx_hi[axis] if pos[axis] >= 0 else approx_lo[axis]
                target = original_high[axis] if pos[axis] >= 0 else original_low[axis]
                if abs(limit) < 1e-6:
                    continue
                weight = max(0.0, (pos[axis] / limit - 0.9) * 10.0)
                pos[axis] += weight * (target - limit)

    for obj in dst.objects:
        used_idx = sorted({p.material_index for p in obj.data.polygons})
        if len(used_idx) < len(obj.data.materials):
            remap = {old: new for new, old in enumerate(used_idx)}
            kept = [obj.data.materials[i] for i in used_idx]
            new_indices = [remap[p.material_index] for p in obj.data.polygons]
            obj.data.materials.clear()
            for mat in kept:
                obj.data.materials.append(mat)
            obj.data.polygons.foreach_set("material_index", new_indices)
            obj.data.update()

    smooth_armor_normals(dst.objects[PART_IDS["装甲"]].data)
    assert bpy.ops.export_scene.gltf(
        filepath=str(folder / FILE),
        export_format="GLB",
        use_active_scene=True,
        export_apply=True,
        export_normals=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
        export_texcoords=False,
        export_yup=True,
    ) == {"FINISHED"}

    with (folder / FILE).open("rb") as stream:
        stream.seek(12)
        length, _ = struct.unpack("<II", stream.read(8))
        package = json.loads(stream.read(length))
    mesh_materials = {
        node["name"]: [package["materials"][p["material"]]["name"]
                       for p in package["meshes"][node["mesh"]]["primitives"]]
        for node in package["nodes"] if "mesh" in node
    }
    assert set(mesh_materials) == set(PART_IDS.values())
    assert "MI_V8_Glazing" in mesh_materials[PART_IDS["走廊"]]
    assert "MI_V7_EngineCore" in mesh_materials[PART_IDS["推进"]]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder / FILE))
    active = bpy.context.scene
    points = []
    triangles = 0
    max_corridor_area = 0.0
    for obj in active.objects:
        if obj.type == "MESH":
            points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
            obj.data.calc_loop_triangles()
            triangles += len(obj.data.loop_triangles)
            if obj.name == "V7_Corridor":
                max_corridor_area = max((p.area for p in obj.data.polygons), default=0.0)
    lo, hi = limits(points)
    assert max_corridor_area < 60.0, f"走廊仍有跨舱异常大面：{max_corridor_area}"
    assert triangles <= 95000 and np.max(np.abs(lo - original_low)) < 0.5 and np.max(np.abs(hi - original_high)) < 0.5, (
        triangles, lo, hi,
    )
    ok, hit, n, _, target, _ = active.ray_cast(bpy.context.evaluated_depsgraph_get(), CAST_ORIGIN, CAST_DIR, distance=350)
    assert ok and target.name == "V7_Dock06" and (hit - dock).length < 0.001 and n.dot(normal) > 0.999, (
        ok, target.name if target else "", rounded(hit), rounded(dock), rounded(n), rounded(normal),
    )

    result = {
        "file": FILE,
        "source": SOURCE.name,
        "pose_frame": 1,
        "controls": {"petal_open": controls[0], "retro_open": controls[1]},
        "units": "metre",
        "gltf_axes": {"bow": [0, 0, -1], "dorsal": [0, 1, 0]},
        "triangles": triangles,
        "size_wingspan_length_height_m": rounded(hi - lo),
        "gltf_bounds_min_m": [float(lo[0]), float(lo[2]), float(-hi[1])],
        "gltf_bounds_max_m": [float(hi[0]), float(hi[2]), float(-lo[1])],
        "source_size_wingspan_length_height_m": rounded(original_high - original_low),
        "window_bays": window_bays,
        "mesh_material_slots": mesh_materials,
        "material_parameters_linear": PBR_SPECS,
        "dock": {
            "source_object": dock_name,
            "node": target.name,
            "blender_point_m": rounded(hit),
            "gltf_point_m": gltf(hit),
            "gltf_outward": gltf(n),
            "approach_ray_origin_gltf_m": gltf(CAST_ORIGIN),
            "approach_ray_direction_gltf": gltf(CAST_DIR),
        },
    }
    (folder / "V7_Docking.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("缎面石墨移动月舰回读通过", triangles, "max_corridor_area=", round(max_corridor_area, 2), rounded(hi - lo), gltf(hit))


OUT.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=OUT) as tmp:
    folder = Path(tmp)
    main(folder)
    for file in (FILE, "V7_Docking.json"):
        (folder / file).replace(OUT / file)
