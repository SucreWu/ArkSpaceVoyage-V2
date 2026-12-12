"""在独立编辑器项目内导入巡航舰体，保留原舰简单碰撞并核对渲染与材质槽。"""

import json
import os
import struct
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m0_assets import DERIVED, REGISTRY, import_meshes
from m0_collision import configure_collision


PARTS = {"V7_Armor", "V7_Corridor", "V7_Dock06", "V7_Gangways", "V7_LoadHull", "V7_Thermal", "V7_Thrusters"}
COMPONENTS = ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems")


def shape_counts(mesh):
    geom = mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
    return [len(geom.get_editor_property(key)) for key in COMPONENTS]


def render_geometry(mesh):
    lod = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=0)
    geometry, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        mesh, ue.DynamicMesh(), ue.GeometryScriptCopyMeshFromAssetOptions(), lod
    )
    if outcome != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("无法读取渲染网格：" + mesh.get_name())
    return geometry


def hull_bounds(geometry):
    box = ue.GeometryScript_MeshQueries.get_mesh_bounding_box(geometry)
    return [getattr(point, axis) for point in (box.min, box.max) for axis in ("x", "y", "z")]


def material_values(material, gltf):
    editor = ue.MaterialEditingLibrary
    pbr = gltf.get("pbrMetallicRoughness", {})
    strength = gltf.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1)
    expected = {
        "BaseColorFactor": pbr.get("baseColorFactor", [1, 1, 1, 1])[:3],
        "MetallicFactor": pbr.get("metallicFactor", 1),
        "RoughnessFactor": pbr.get("roughnessFactor", 1),
        "EmissiveFactor": gltf.get("emissiveFactor", [0, 0, 0]),
        "EmissiveStrength": strength,
    }
    values = {}
    for name, value in expected.items():
        if isinstance(value, list):
            color = editor.get_material_instance_vector_parameter_value(material, name)
            readback = [color.r, color.g, color.b]
            diff = max(abs(a - b) for a, b in zip(value, readback))
        else:
            readback = editor.get_material_instance_scalar_parameter_value(material, name)
            diff = abs(readback - value)
        if diff > 0.002:
            raise ValueError(f"{material.get_name()} 材质参数 {name} 不符：GLB={value}，UE={readback}")
        values[name] = readback
    return values


def run():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if not (root / "MoonshipImport.uproject").is_file():
        raise RuntimeError("只允许在隔离导入工程中执行")
    with (DERIVED / "E04/V7_CruiseHull.glb").open("rb") as stream:
        stream.seek(12)
        length, kind = struct.unpack("<II", stream.read(8))
        if kind != 0x4E4F534A:
            raise ValueError("舰体缺少 glTF 资源表")
        gltf = json.loads(stream.read(length))
    nodes = {node["name"]: gltf["meshes"][node["mesh"]] for node in gltf["nodes"] if "mesh" in node}
    if set(nodes) != PARTS or len(nodes) != 7:
        raise ValueError("舰体节点与关卡引用不匹配")
    materials = [item["name"] for item in gltf["materials"]]
    package = "/Game/Voyage/E04/V7_CruiseHull"
    result = {"meshes": {}, "materials": materials}
    dock = json.loads((DERIVED / "E04/V7_Docking.json").read_text(encoding="utf-8"))
    x, z, y = dock["dock"]["gltf_point_m"]
    bridge = (ue.Vector(x * 100, -28500, z * 100), ue.Vector(x * 100, y * 100 - 300, z * 100))
    for mesh in import_meshes("E04", "V7_CruiseHull"):
        name = mesh.get_name()
        source = ue.load_asset(f"/Game/CollisionReference/StaticMeshes/{name}")
        if source is None:
            raise RuntimeError("未找到原有碰撞：" + name)
        geometry = render_geometry(mesh)
        bounds = hull_bounds(geometry)
        old_bounds = hull_bounds(render_geometry(source))
        flag = source.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
        # 外廓变化超过一米的舰体重新贴合简化碰撞，现有的桥廊保护区同样参与凸包分解。
        rebuilt = max(abs(a - b) for a, b in zip(bounds, old_bounds)) > 100
        if rebuilt:
            configure_collision(mesh, "E04_Moonship", bridge)
        else:
            shapes = ue.GeometryScript_Collision.get_simple_collision_from_static_mesh(source)
            ue.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                shapes, mesh, ue.GeometryScriptSetSimpleCollisionOptions(emit_transaction=False)
            )
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", flag)
            if shape_counts(mesh) != shape_counts(source):
                raise RuntimeError("原有扫掠碰撞形状未完整保留：" + name)
        if not any(shape_counts(mesh)) or mesh.get_editor_property("body_setup").get_editor_property("collision_trace_flag") != flag:
            raise RuntimeError("舰体扫掠/射线碰撞参数不符：" + name)
        primitives = nodes[name]["primitives"]
        active = {materials[prim["material"]] for prim in primitives}
        slots = mesh.get_editor_property("static_materials")
        assigned = [slot.get_editor_property("material_interface") for slot in slots]
        if any(item is None or not item.get_path_name().startswith(package + "/Materials/") for item in assigned):
            raise RuntimeError("存在缺失或引用临时包的材质：" + name)
        if {item.get_name() for item in assigned} != active:
            raise RuntimeError("渲染网格材质与 GLB 分组不一致：" + name)
        actual = geometry.get_triangle_count()
        expected = sum(gltf["accessors"][prim["indices"]]["count"] // 3 for prim in primitives)
        if actual != expected:
            raise RuntimeError(f"{name} 的 GLB 三角数 {expected} 与 UE 渲染 LOD0 {actual} 不符")
        if not REGISTRY.save_loaded_asset(mesh, False):
            raise RuntimeError("无法保存舰体：" + name)
        result["meshes"][name] = {"triangles": actual, "slots": [item.get_name() for item in assigned],
                                  "collision": shape_counts(mesh), "rebuilt": rebuilt,
                                  "bounds_cm": bounds, "trace": str(flag)}
    if set(result["meshes"]) != PARTS:
        raise RuntimeError("七件舰体未完整导入")
    result["material_values"] = {}
    for definition in gltf["materials"]:
        name = definition["name"]
        surface = REGISTRY.load_asset(f"{package}/Materials/{name}")
        if not surface:
            raise RuntimeError("缺少舰体材质：" + name)
        result["material_values"][name] = material_values(surface, definition)
    Path(os.environ["ARK_HULL_REPORT"]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    ue.log("舰体渲染、材质槽与碰撞已在隔离工程核对")


if __name__ == "__main__":
    run()
