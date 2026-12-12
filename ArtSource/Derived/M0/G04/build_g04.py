"""提取猎户座前景冷尘脊，检查真实遮挡和通过三枚中继的绕行。"""

import json
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
SOURCE = ROOT / "核心资产/天体/G04-猎户座大星云/G04-猎户座大星云.blend"
ORDER = ["Entry", "RelayA", "RelayB", "RelayC", "Exit"]
NODES = dict(zip(ORDER, map(Vector, [
    (8, -7, 1), (10.9, -6.0, 1), (11.6, -2.85, 1), (10.9, 0.4, 1), (8, 1.3, 1)
])))
MIN_LINK, MAX_LINK = 1.0, 3.7


def mesh_tree(obj):
    return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


def hit(tree, p, q):
    delta = q - p
    return tree.ray_cast(p, delta.normalized(), delta.length)[0]


def evaluate(tree, points):
    edges = []
    for a, b in combinations(ORDER, 2):
        dist = (points[a] - points[b]).length
        if MIN_LINK <= dist <= MAX_LINK and hit(tree, points[a], points[b]) is None:
            edges.append([a, b])
    return edges


def stamp(v):
    return [round(n, 5) for n in v]


def ue(p):
    return stamp((p.x * 100, -p.y * 100, p.z * 100))


bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
collection = next(c for c in bpy.data.collections if c.name.startswith("06 · 灰模"))
original = collection.objects["灰模 · 冷尘脊"]
source_tree = mesh_tree(original)
scene = bpy.data.scenes.new("G04 航标遮挡")
bpy.context.window.scene = scene
wall = bpy.data.objects.new("G04_DustTrace", original.data.copy())
scene.collection.objects.link(wall)
wall.matrix_world = original.matrix_world.copy()
wall.data.materials.clear()
wall.select_set(True)
bpy.context.view_layer.objects.active = wall
mod = wall.modifiers.new("静态碰撞减面", "DECIMATE")
mod.ratio = 0.13
bpy.ops.object.modifier_apply(modifier=mod.name)
tri = wall.modifiers.new("碰撞三角化", "TRIANGULATE")
bpy.ops.object.modifier_apply(modifier=tri.name)
bpy.ops.export_scene.gltf(filepath=str(OUT / "G04_DustTrace.glb"), export_format="GLB",
                          use_active_scene=True, use_selection=True, export_yup=True,
                          export_texcoords=False, export_normals=False, export_materials="NONE",
                          export_animations=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(OUT / "G04_DustTrace.glb"))
meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
assert len(meshes) == 1 and meshes[0].name == "G04_DustTrace", "读回暗尘墙不唯一"
readback = mesh_tree(meshes[0])
blocked = hit(readback, NODES["Entry"], NODES["Exit"])
source_hit = hit(source_tree, NODES["Entry"], NODES["Exit"])
assert blocked is not None and source_hit is not None, "直连必须在源壁与派生壁同时命中"
required = [list(pair) for pair in zip(ORDER, ORDER[1:])]
assert evaluate(source_tree, NODES) == required and evaluate(readback, NODES) == required, "三枚中继未形成唯一的绕行链"
same_side = {**NODES, "RelayB": Vector((11.6, -6.1, 1)), "RelayC": Vector((13.5, -5.4, 1))}
invalid_edges = evaluate(readback, same_side)
assert evaluate(source_tree, same_side) == invalid_edges, "同侧反例在源壁与派生壳的结果不同"
assert all("Exit" not in edge for edge in invalid_edges), "入口同侧反例仍然连通出口"
data = {
    "source": "G04 母源第 06 灰模集合的冷尘脊等值壳，作为航标信号专用的静态遮挡体",
    "units": "原母源展示单位，与 G04 原移动代理同原点及同尺度；按 glTF 米制默认导入时 UE 坐标单位为厘米",
    "triangles": len(meshes[0].data.polygons), "sample_link_range": [MIN_LINK, MAX_LINK],
    "anchors_blender": {key: stamp(v) for key, v in NODES.items()},
    "anchors_ue_cm": {key: ue(v) for key, v in NODES.items()},
    "blocked_straight_hit_blender": stamp(blocked), "source_straight_hit_blender": stamp(source_hit),
    "clear_edges": required, "edge_lengths": [round((NODES[a] - NODES[b]).length, 5) for a, b in required],
    "same_side_negative": {"anchors_blender": {key: stamp(v) for key, v in same_side.items()},
                           "valid_edges": invalid_edges, "exit_connected": False},
}
(OUT / "G04_Relay.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("冷尘脊静态碰撞、入口直连阻挡、三中继绕行和同侧反例验证通过。")
