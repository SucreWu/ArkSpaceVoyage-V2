"""在独立项目生成层界勘察舰、移动端 PBR 材质和本舰专用碰撞。"""

import json
import os
import struct
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_moonship_hull import hull_bounds, material_values, render_geometry, shape_counts
from m0_assets import DERIVED, REGISTRY, import_meshes
from m0_collision import preserve_bridge


BASE = "/Game/Voyage/E04/LayerSurveyHull"
LIVERY = {"M_Layer_Alloy", "M_Layer_Pearl", "M_Layer_Grey"}
CORE = "M_LS_DriveCore"
PARTS = {"Layer_Upper", "Layer_Lower", "Layer_Dock06", "Layer_Engines"}
MAPS = {"T_LS_Armor_BaseColor": ("BaseColorTexture",), "T_LS_Armor_Normal": ("NormalTexture",),
        "T_LS_Armor_ORM": ("OcclusionTexture", "MetallicRoughnessTexture")}


def engine_vector(point):
    x, z, y = point
    return ue.Vector(100 * x, 100 * y, 100 * z)


def layer_collision(mesh, geometry, low_high, bridge):
    mesh.modify()
    collision = ue.GeometryScript_Collision
    name = mesh.get_name()
    if name in ("Layer_Dock06", "Layer_Frames", "Layer_Scanner", "Layer_Engines", "Layer_Service"):
        # 每根格架、百叶与喷嘴是独立实物；独立凸包不会把成排构件之间的泊位封死。
        ue.GeometryScript_MeshRepair.weld_mesh_edges(geometry, ue.GeometryScriptWeldEdgesOptions(tolerance=0.001))
        options = ue.GeometryScriptCollisionFromMeshOptions()
        options.emit_transaction = False
        options.method = ue.GeometryScriptCollisionGenerationMethod.CONVEX_HULLS
        options.convex_hull_target_face_count = 40 if name == "Layer_Dock06" else 20
        options.max_shape_count = 0 if name == "Layer_Dock06" else 48
        collision.set_static_mesh_collision_from_mesh(geometry, mesh, options)
    else:
        # 只有包围盒靠近对接口的构件需要保留栈桥负空间，远处构件采用限量凸包。
        intersects = all(low_high[i] - 248 <= max(getattr(bridge[0], a), getattr(bridge[1], a)) and
                         low_high[i + 3] + 248 >= min(getattr(bridge[0], a), getattr(bridge[1], a))
                         for i, a in enumerate(("x", "y", "z")))
        if intersects:
            preserve_bridge(mesh, geometry, bridge)
        elif not ue.get_default_object(ue.StaticMeshEditorSubsystem).set_convex_decomposition_collisions(mesh, 24, 20, 120000):
            raise RuntimeError("舰体凸包无法生成：" + mesh.get_name())
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
    if not any(shape_counts(mesh)) or not REGISTRY.save_loaded_asset(mesh, False):
        raise RuntimeError("舰体简单碰撞无法保存：" + mesh.get_name())


def texture_info(name):
    tex = REGISTRY.load_asset(f"{BASE}/Textures/{name}")
    if not tex:
        raise ValueError("缺少移动端贴图：" + name)
    mask = name.endswith("_ORM")
    normal = name.endswith("_Normal")
    color = not (mask or normal)
    if mask or normal:
        setting = ue.TextureCompressionSettings.TC_MASKS if mask else ue.TextureCompressionSettings.TC_NORMALMAP
        tex.set_editor_property("compression_settings", setting)
    tex.set_editor_property("srgb", color)
    if not REGISTRY.save_loaded_asset(tex, False):
        raise ValueError("贴图无法保存：" + name)
    width, height = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
    required_size = 2048 if name in MAPS else 512 if name == "T_LS_MirrorCoating" else None
    if required_size is not None and (width, height) != (required_size, required_size):
        raise ValueError(f"{name} 的实际纹理尺寸为 {width}×{height}")
    return {"size": [width, height], "sRGB": tex.get_editor_property("srgb"),
            "compression": str(tex.get_editor_property("compression_settings"))}


def run():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if not (root / "MoonshipImport.uproject").is_file():
        raise RuntimeError("请使用隔离工程导入舰体")
    with (DERIVED / "E04/LayerSurveyHull.glb").open("rb") as stream:
        stream.seek(12)
        length, kind = struct.unpack("<II", stream.read(8))
        if kind != 0x4e4f534a:
            raise ValueError("缺少 GLB 资源表")
        doc = json.loads(stream.read(length))
    nodes = {node["name"]: doc["meshes"][node["mesh"]] for node in doc["nodes"] if "mesh" in node}
    mats = [mat["name"] for mat in doc["materials"]]
    images = [tex["name"] for tex in doc["images"]]
    if not PARTS.issubset(nodes) or not (LIVERY | {CORE}).issubset(mats) or not MAPS.keys() <= set(images):
        raise ValueError(f"舰体缺少结构或 PBR 资产：{list(nodes)}，{mats}，{images}")
    # 导出器可为多个材质建立不同的 glTF texture 索引；确认采样相同后在 UE 共用其源图。
    samplers = {}
    for texture in doc["textures"]:
        source = images[texture["source"]]
        settings = doc["samplers"][texture["sampler"]].copy() if "sampler" in texture else {}
        settings.pop("name", None)
        if source in samplers and samplers[source] != settings:
            raise ValueError("同一贴图包含不同采样设置：" + source)
        samplers[source] = settings
    dock = json.loads((DERIVED / "E04/LayerSurveyDocking.json").read_text(encoding="utf-8"))["dock"]
    face = engine_vector(dock["gltf_point_m"])
    outward = engine_vector(dock["gltf_outward"])
    direction = outward / outward.length()
    bridge = (engine_vector(dock.get("approach_start_gltf_m", [0, 7.8, -285])), face + direction * 300)
    result = {"meshes": {}, "materials": mats}
    for mesh in import_meshes("E04", "LayerSurveyHull"):
        name = mesh.get_name()
        primitives = nodes[name]["primitives"]
        geometry = render_geometry(mesh)
        rendered = geometry.get_triangle_count()
        expected = sum(doc["accessors"][p["indices"]]["count"] // 3 for p in primitives)
        if rendered != expected:
            raise ValueError(f"{name} 的 GLB / 实际 LOD0 三角数不同：{expected} / {rendered}")
        slots = [slot.get_editor_property("material_interface") for slot in mesh.get_editor_property("static_materials")]
        if any(not mat or not mat.get_path_name().startswith(BASE + "/Materials/") for mat in slots):
            raise ValueError("舰体引用了外来或缺失的材质：" + name)
        names = [mat.get_name() for mat in slots]
        if set(names) != {mats[p["material"]] for p in primitives} or (name == "Layer_Engines") != (CORE in names):
            raise ValueError(f"{name} 各材质槽或喷口位置不匹配：{names}")
        bounds = hull_bounds(geometry)
        ref = "/Game/CollisionReference/StaticMeshes/" + name
        if REGISTRY.does_asset_exist(ref):
            baseline = REGISTRY.load_asset(ref)
            collision = ue.GeometryScript_Collision
            collision.set_simple_collision_of_static_mesh(collision.get_simple_collision_from_static_mesh(baseline), mesh,
                ue.GeometryScriptSetSimpleCollisionOptions(emit_transaction=False))
            old_flag = baseline.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", old_flag)
            if shape_counts(mesh) != shape_counts(baseline) or not any(shape_counts(mesh)) or not REGISTRY.save_loaded_asset(mesh, False):
                raise ValueError("原有简单碰撞未能完整复用：" + name)
        else:
            layer_collision(mesh, geometry, bounds, bridge)
        result["meshes"][name] = {"triangles": rendered, "slots": names, "bounds_cm": bounds, "collision": shape_counts(mesh)}
    result["textures"] = {name: texture_info(name) for name in images}
    result["material_values"] = {}
    result["texture_bindings"] = {}
    for definition in doc["materials"]:
        name = definition["name"]
        mat = REGISTRY.load_asset(f"{BASE}/Materials/{name}")
        result["material_values"][name] = material_values(mat, definition)
        slots = MAPS if name in LIVERY else {"T_LS_MirrorCoating": ("BaseColorTexture",)} if name == "M_LS_SegmentedMirror" else {}
        if not slots:
            continue
        bindings = {}
        for texture, params in slots.items():
            for param in params:
                bound = ue.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mat, param)
                canonical = REGISTRY.load_asset(f"{BASE}/Textures/{texture}")
                if bound != canonical:
                    if not bound or not bound.get_name().startswith(texture):
                        raise ValueError(f"{name} 的 {param} 没有取用 {texture}")
                    ue.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mat, param, canonical)
                if ue.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mat, param) != canonical:
                    raise ValueError(f"{name} 的 {param} 无法绑定同一份移动贴图")
                bindings[param] = texture
        if not REGISTRY.save_loaded_asset(mat, False):
            raise ValueError("无法保存共用贴图的材质：" + name)
        result["texture_bindings"][name] = bindings
    if result["material_values"][CORE]["EmissiveStrength"] <= 0:
        raise ValueError("推进器缺少可调的自发光强度")
    Path(os.environ["ARK_HULL_REPORT"]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    ue.log("层界勘察舰结构、航行碰撞、装甲贴图与动态推进器材质均已验证")


if __name__ == "__main__":
    run()
