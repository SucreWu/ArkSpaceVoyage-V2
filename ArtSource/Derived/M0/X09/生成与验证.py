"""从 X09 固定观测位和移动交换件读取可见弧区，生成触点和配对测试。"""

import json
from itertools import combinations
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
BODY = ROOT / "核心资产/天体/X09-SMACS0723引力透镜星系团"
SOURCE = BODY / "X09-SMACS0723引力透镜星系团.blend"
EXCHANGE = BODY / "X09-观测视场-移动代理.glb"


def pixels(image):
    array = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(array)
    return array.reshape(image.size[1], image.size[0], 4)


def visible_point(obj, emission, opacity):
    mesh = obj.data
    mesh.calc_loop_triangles()
    uv_layer = mesh.uv_layers.active.data
    best_score, best_point = 0.0, None
    for tri in mesh.loop_triangles:
        uv = [uv_layer[i].uv.copy() for i in tri.loops]
        positions = [obj.matrix_world @ mesh.vertices[i].co for i in tri.vertices]
        for i in range(1, 16):
            for j in range(1, 17 - i):
                a, b, c = i / 18, j / 18, (18 - i - j) / 18
                u, v = a * uv[0] + b * uv[1] + c * uv[2]
                y = min(opacity.shape[0] - 1, int(v * opacity.shape[0]))
                x = min(opacity.shape[1] - 1, int(u * opacity.shape[1]))
                rgb = emission[y, x, :3]
                alpha = float(opacity[y, x, 3])
                score = alpha * float(np.dot(rgb, (0.2126, 0.7152, 0.0722)))
                if score > best_score and alpha >= 0.5:
                    best_score = score
                    best_point = a * positions[0] + b * positions[1] + c * positions[2]
    if best_point is None:
        raise RuntimeError(f"弧区缺少可见的发光像素，{obj.name}")
    return best_point


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    src = next(s for s in bpy.data.scenes if s.name.startswith("01"))
    bpy.context.window.scene = src
    width, height = src.render.resolution_x, src.render.resolution_y
    with bpy.context.temp_override(scene=src, view_layer=src.view_layers[0]):
        camera = src.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        matrix = camera.matrix_world.copy()
        scale = camera.data.ortho_scale
    sources = {}
    for letter in ("A", "B"):
        obj = next(o for o in src.objects if f"同源弧 {letter}" in o.name)
        sources[letter] = {"node": obj.name.split("｜", 1)[1], "evidence": obj["配对证据"], "url": obj["图源"]}
    distractor = next(o for o in src.objects if o.name.startswith("弧区 3｜"))
    assert "配对证据" not in distractor
    sources["C"] = {"node": distractor.name}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(EXCHANGE))
    scene = bpy.context.scene
    camera_data = bpy.data.cameras.new("固定观测位")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = scale
    camera = bpy.data.objects.new("固定观测位", camera_data)
    scene.collection.objects.link(camera)
    camera.matrix_world = matrix
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()
    material = bpy.data.materials["测光贴图集 0"]
    surface = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    emission = pixels(surface.inputs["Emission Color"].links[0].from_node.image)
    opacity = pixels(surface.inputs["Alpha"].links[0].from_node.image)
    anchors = {}
    radius = 9
    for letter, source in sources.items():
        obj = scene.objects[source["node"]]
        p = visible_point(obj, emission, opacity)
        projected = world_to_camera_view(scene, camera, p)
        u, v = projected.x, 1.0 - projected.y
        assert 0.0 < u < 1.0 and 0.0 < v < 1.0
        anchors[letter] = {
            "mesh": obj.name, "field_uv_top_left": [round(u, 7), round(v, 7)],
            "gltf_point": [round(p.x, 7), round(p.z, 7), round(-p.y, 7)],
            "group": "niriss-confirmed-pair" if letter in "AB" else "fixture-only-C",
            "evidence": source.get("evidence", "C 只作错配测试，未判定真实背景源身份。"),
            "source_url": source.get("url"),
        }
    for a, b in combinations(anchors.values(), 2):
        diff = (np.array(a["field_uv_top_left"]) - b["field_uv_top_left"]) * [width, height]
        assert np.linalg.norm(diff) > 2 * radius

    def pick(u, v):
        found = []
        for key, anchor in anchors.items():
            au, av = anchor["field_uv_top_left"]
            if ((u-au) * width) ** 2 + ((v-av) * height) ** 2 <= radius ** 2:
                found.append(key)
        return found[0] if len(found) == 1 else None

    cases = []
    for left, right, expected in (("A", "B", True), ("B", "A", True), ("A", "A", False), ("A", "C", False)):
        one = pick(*anchors[left]["field_uv_top_left"])
        two = pick(*anchors[right]["field_uv_top_left"])
        assert one == left and two == right
        passed = one != two and anchors[one]["group"] == anchors[two]["group"]
        assert passed == expected
        cases.append({"selection": [one, two], "expected_pass": expected})
    assert pick(0, 0) is None
    data = {
        "id": "X09", "schema": 1, "glb": EXCHANGE.relative_to(ROOT).as_posix(),
        "camera": {"projection": "orthographic", "gltf_position": [0, 0, 48],
                   "gltf_forward": [0, 0, -1], "gltf_up": [0, 1, 0], "frame_px": [width, height],
                   "frame_world_height": round(scale, 5)},
        "hotspot_radius_reference_px": radius, "anchors": anchors, "test_cases": cases,
    }
    (OUT / "X09_ArcPairs.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已验证三个点击热区、正反序配对、重复选择、测试错配和空白点击")


main()
