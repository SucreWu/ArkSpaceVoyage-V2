"""从 E04-近地母港.blend 导出真实 F01 空间站移动代理 GLB（替换 UE 白盒方块），严格保留 ASCII 资产与材质标识。"""

import math
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np


OUT = Path(__file__).resolve().parent
SOURCE = OUT.parents[3] / "ArtSource/Blender/Environments/E04/E04-近地母港.blend"
FILE = "F01_Station.glb"

F01_MATS = {
    "MI_F01_Solar": {"color": (0.028, 0.095, 0.255), "metallic": 0.55, "roughness": 0.28},
    "MI_F01_DockYellow": {"color": (0.86, 0.48, 0.09), "metallic": 0.45, "roughness": 0.36},
    "MI_F01_Aluminum": {"color": (0.56, 0.62, 0.68), "metallic": 0.72, "roughness": 0.34},
    "MI_F01_Ivory": {"color": (0.76, 0.74, 0.68), "metallic": 0.28, "roughness": 0.42},
    "MI_F01_Shroud": {"color": (0.045, 0.062, 0.080), "metallic": 0.72, "roughness": 0.32},
    "MI_F01_Beacon": {
        "color": (0.24, 0.85, 0.92),
        "metallic": 0.10,
        "roughness": 0.22,
        "emission": (0.24, 0.88, 0.96),
        "emission_strength": 3.8,
    },
}


def map_material(name):
    if "光伏" in name:
        return "MI_F01_Solar"
    if "黄标" in name:
        return "MI_F01_DockYellow"
    if "测位灯" in name:
        return "MI_F01_Beacon"
    if "铝" in name:
        return "MI_F01_Aluminum"
    if "遮光" in name:
        return "MI_F01_Shroud"
    return "MI_F01_Ivory"


def main(folder):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    mat_keys = list(F01_MATS.keys())
    mat_idx = {k: i for i, k in enumerate(mat_keys)}

    vertices, faces, mats, smooths = [], [], [], []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.name.startswith("F01"):
            continue
        mesh = obj.data
        xf = obj.matrix_world
        pts = [xf @ v.co for v in mesh.vertices]
        offset = len(vertices)
        vertices.extend(pts)
        mesh.calc_loop_triangles()
        for tri in mesh.loop_triangles:
            slot = mesh.materials[tri.material_index] if tri.material_index < len(mesh.materials) else None
            key = map_material(slot.name if slot else "")
            faces.append(tuple(offset + i for i in tri.vertices))
            mats.append(mat_idx[key])
            smooths.append(bool(tri.use_smooth))

    assert faces, "未找到 F01 空间站网格"
    pts_np = np.asarray([(v.x, v.y, v.z) for v in vertices])
    center = (pts_np.min(axis=0) + pts_np.max(axis=0)) * 0.5
    centered = [(v.x - center[0], v.y - center[1], v.z - center[2]) for v in vertices]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    dst = bpy.context.scene
    materials = []
    for key, spec in F01_MATS.items():
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*spec["color"], 1.0)
        bsdf.inputs["Metallic"].default_value = spec["metallic"]
        bsdf.inputs["Roughness"].default_value = spec["roughness"]
        if "emission" in spec:
            bsdf.inputs["Emission Color"].default_value = (*spec["emission"], 1.0)
            bsdf.inputs["Emission Strength"].default_value = spec["emission_strength"]
        materials.append(mat)

    mesh = bpy.data.meshes.new("F01_Station")
    mesh.from_pydata(centered, [], faces)
    for m in materials:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", mats)
    mesh.polygons.foreach_set("use_smooth", smooths)
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0005)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("F01_Station", mesh)
    dst.collection.objects.link(obj)
    split = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    split.use_edge_angle = True
    split.split_angle = math.radians(35.0)
    with bpy.context.temp_override(object=obj):
        bpy.ops.object.modifier_apply(modifier=split.name)

    # 清除未使用的材质槽
    used = sorted({p.material_index for p in obj.data.polygons})
    if len(used) < len(obj.data.materials):
        remap = {o: n for n, o in enumerate(used)}
        kept = [obj.data.materials[i] for i in used]
        remapped = [remap[p.material_index] for p in obj.data.polygons]
        obj.data.materials.clear()
        for m in kept:
            obj.data.materials.append(m)
        obj.data.polygons.foreach_set("material_index", remapped)
        obj.data.update()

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

    size = pts_np.max(axis=0) - pts_np.min(axis=0)
    print("F01 空间站导出通过", len(mesh.polygons), [round(float(x), 2) for x in size])


with tempfile.TemporaryDirectory(dir=OUT) as tmp:
    folder = Path(tmp)
    main(folder)
    (folder / FILE).replace(OUT / FILE)
