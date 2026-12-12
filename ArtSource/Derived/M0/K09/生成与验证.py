"""从正式归档另存土星移动资产，再从输出的 GLB 独立读回核对路线和取证面。"""

import json
import math
import struct
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
SOURCE = ROOT / "核心资产/天体/S10-土星与近环冰群/S10-土星与K09补全.blend"
GLOBAL = "S10_Saturn.glb"
FIELD = "K09_IceField.glb"
COLLISION = "K09_Collision.glb"
ROUTE = "K09_Route.json"
GATE_SIDES = (Vector((1.2, 5.54, -0.89)), Vector((6.96, 5.38, 0.99)))
RADIUS = 1.0
SAFETY = 0.5
STEP = 0.04
FIELD_NAMES = {
    "S10 移动裂冰 · 主块": "IceCore",
    "S10 移动裂冰 · 裂片 1": "IceShard1",
    "S10 移动裂冰 · 裂片 2": "IceShard2",
    "近场冰群": "IceNear",
    "中景冰群": "IceMid",
    "远景冰群": "IceFar",
    "细碎冰粒簇": "IceDust",
}


GLOBE_NAMES = ("SaturnBody", "RingD", "RingC", "RingB", "RingCassini1", "RingCassini2", "RingCassini3",
               "RingAInner", "RingAOuter", "RingAKeeler", "RingF")
GLOBE_PREFIXES = ("土星球面", "D 环", "C 环", "B 环", "卡西尼缝内细环一", "卡西尼缝内细环二", "卡西尼缝内细环三",
                  "A 环 · 恩克缝内侧", "A 环 · 恩克缝外侧", "A 环 · 基勒缝外侧", "F 环")
MATERIALS = {"霜覆盖冰壳": "MI_IceCrust", "峡纹断面": "MI_IceFracture", "环粒 · 冷暖冰质": "MI_IceParticle",
             "碎冰微粒 · 冷白反射": "MI_IceDust", "本体云带及定向照明": "MI_SaturnBody",
             "环带相位色与透明度 · 双面": "MI_SaturnRings"}
TEXTURES = {"移动裂冰三面": "T_IceSurface", "土星移动云带": "T_SaturnClouds", "土星移动环带": "T_SaturnRings"}


def name_resources():
    # 只改当前派生进程内的数据块，归档文件只读。
    for name, output in MATERIALS.items():
        material = bpy.data.materials[name]
        material.name = output
        if output == "MI_IceParticle":
            surface = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            for link in list(surface.inputs["Base Color"].links):
                material.node_tree.links.remove(link)
            surface.inputs["Base Color"].default_value = (0.30, 0.43, 0.55, 1)
            surface.inputs["Roughness"].default_value = 0.78
            surface.inputs["Metallic"].default_value = 0.0
    for name, output in TEXTURES.items():
        bpy.data.images[name].name = output


def source_scene(prefix):
    return next(s for s in bpy.data.scenes if s.name.startswith(prefix))


def export_scene(scene, path):
    bpy.context.window.scene = scene
    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
        status = bpy.ops.export_scene.gltf(
            filepath=str(path), export_format="GLB", use_active_scene=True,
            export_animations=False, export_cameras=False, export_lights=False,
            export_yup=True, export_texcoords=True, export_extras=False,
        )
    if status != {"FINISHED"}:
        raise RuntimeError(f"无法导出 {path.name}")


def new_object(scene, name, mesh):
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def mesh_part(mesh, indices):
    result = mesh.copy()
    bm = bmesh.new()
    bm.from_mesh(result)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in indices], context="VERTS")
    bm.to_mesh(result)
    bm.free()
    return result


def islands(mesh):
    neighbours = [[] for v in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbours[a].append(b)
        neighbours[b].append(a)
    seen = set()
    for start in range(len(neighbours)):
        if start in seen:
            continue
        component = {start}
        pending = [start]
        seen.add(start)
        while pending:
            for adjacent in neighbours[pending.pop()]:
                if adjacent not in seen:
                    component.add(adjacent)
                    seen.add(adjacent)
                    pending.append(adjacent)
        yield component


def bounds(points):
    return tuple(Vector([f(p[i] for p in points) for i in range(3)]) for f in (min, max))


def split_gate_ice(scene, mesh):
    components = list(islands(mesh))
    centers = []
    for part in components:
        lower, upper = bounds([mesh.vertices[i].co for i in part])
        centers.append((lower + upper) / 2)
    rest = set(range(len(mesh.vertices)))
    for ref, name in zip(GATE_SIDES, ("IceGateLeft", "IceGateRight")):
        index = min(range(len(centers)), key=lambda i: (centers[i] - ref).length)
        if (centers[index] - ref).length > 0.03:
            raise ValueError("通道冰块的位置与归档版本不符")
        new_object(scene, name, mesh_part(mesh, components[index]))
        rest.difference_update(components[index])
    new_object(scene, "IceNear", mesh_part(mesh, rest))


def create_visuals():
    globe = bpy.data.scenes.new("S10_Saturn")
    field = bpy.data.scenes.new("K09_IceField")
    for prefix, dest in (("08", globe), ("09", field)):
        src = source_scene(prefix)
        bpy.context.window.scene = src
        with bpy.context.temp_override(scene=src, view_layer=src.view_layers[0]):
            graph = bpy.context.evaluated_depsgraph_get()
            for obj in src.objects:
                if obj.type != "MESH":
                    continue
                evaluated = obj.evaluated_get(graph)
                mesh = evaluated.data.copy()
                mesh.transform(evaluated.matrix_world)
                if prefix == "08":
                    new_object(dest, next(label for key, label in zip(GLOBE_PREFIXES, GLOBE_NAMES) if obj.name.startswith(key)), mesh)
                elif obj.name == "近场冰群":
                    split_gate_ice(dest, mesh)
                else:
                    new_object(dest, FIELD_NAMES[obj.name], mesh)
    return globe, field


def create_collision(field):
    scene = bpy.data.scenes.new("K09_Collision")
    pts = [v.co for obj in field.objects if obj.name in {"IceCore", "IceShard1", "IceShard2"}
           for v in obj.data.vertices]
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    hull = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
    faces = [e for e in hull["geom"] if isinstance(e, bmesh.types.BMFace)]
    used = {v for face in faces for v in face.verts}
    mapping = {v: i for i, v in enumerate(sorted(used, key=lambda v: tuple(v.co)))}
    mesh = bpy.data.meshes.new("裂冰整体凸包")
    mesh.from_pydata([v.co.copy() for v in mapping], [], [[mapping[v] for v in f.verts] for f in faces])
    bm.free()
    new_object(scene, "Body_MainSealed", mesh)
    for obj in field.objects:
        if obj.name in {"IceCore", "IceShard1", "IceShard2"}:
            continue
        mesh = bpy.data.meshes.new("冰群碰撞")
        if obj.name == "IceDust":
            # 每颗细粒是一个三角形，保留其轮廓可减少额外三角面。
            mesh.from_pydata([v.co[:] for v in obj.data.vertices], [],
                             [p.vertices[:] for p in obj.data.polygons])
        else:
            vertices, faces = [], []
            for component in islands(obj.data):
                pts = [obj.data.vertices[i].co for i in component]
                lo, hi = bounds(pts)
                off = len(vertices)
                vertices.extend((x, y, z) for z in (lo.z, hi.z) for y in (lo.y, hi.y) for x in (lo.x, hi.x))
                for face in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4),
                             (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
                    faces.append(tuple(off + i for i in face))
            mesh.from_pydata(vertices, [], faces)
        new_object(scene, "Body_" + obj.name, mesh)
    return scene


def read_geometry(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    vertices, triangles, labels = [], [], []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        base = len(vertices)
        vertices.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        obj.data.calc_loop_triangles()
        for tri in obj.data.loop_triangles:
            triangles.append(tuple(base + i for i in tri.vertices))
            mats = obj.data.materials
            labels.append((obj.name, mats[tri.material_index].name if mats and mats[tri.material_index] else ""))
    return BVHTree.FromPolygons(vertices, triangles, all_triangles=True), labels


def glb_json(path):
    with path.open("rb") as file:
        file.seek(12)
        length, kind = struct.unpack("<II", file.read(8))
        assert kind == 0x4e4f534a
        return json.loads(file.read(length))


def xyz(v):
    return [round(x, 7) for x in v]


def gltf(v):
    return xyz((v.x, v.z, -v.y))


def run(tmp):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    reference = source_scene("04")
    bpy.context.window.scene = reference
    with bpy.context.temp_override(scene=reference, view_layer=reference.view_layers[0]):
        cam = reference.camera.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        old_lens = cam.translation.copy()
        direction = cam.to_quaternion() @ Vector((0, 0, -1))
    target = old_lens + direction * 0.5
    right = direction.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(direction).normalized()
    direction = (direction - right * math.tan(math.radians(2)) - up * math.tan(math.radians(18))).normalized()
    center = target - direction * 2.70
    lens = center + direction * 0.65
    src = source_scene("09")
    bpy.context.window.scene = src
    with bpy.context.temp_override(scene=src, view_layer=src.view_layers[0]):
        sun = next(o for o in src.objects if "暖日光" in o.name)
        rotation = sun.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.to_quaternion()
        toward_sun = rotation @ Vector((0, 0, 1))
    name_resources()
    globe, field = create_visuals()
    collision = create_collision(field)
    for scene, name in ((globe, GLOBAL), (field, FIELD), (collision, COLLISION)):
        export_scene(scene, tmp / name)
    gj = glb_json(tmp / GLOBAL)
    assert len(gj["meshes"]) == 11 and len(gj["images"]) == 2
    assert all(m.get("extensions", {}).get("KHR_materials_unlit") is not None for m in gj["materials"])
    assert any(m.get("alphaMode") == "BLEND" for m in gj["materials"])
    assert all("bufferView" in img for img in gj["images"])
    for name in (GLOBAL, FIELD, COLLISION):
        doc = glb_json(tmp / name)
        assert all(item["name"].isascii() for key in ("nodes", "meshes", "materials", "images")
                   for item in doc.get(key, [])), name
    ice = glb_json(tmp / FIELD)
    particle = next(m for m in ice["materials"] if m["name"] == "MI_IceParticle")["pbrMetallicRoughness"]
    assert all(abs(a-b) < 1e-4 for a,b in zip(particle["baseColorFactor"], (0.30,0.43,0.55,1)))
    assert abs(particle["roughnessFactor"] - 0.78) < 1e-4 and particle["metallicFactor"] == 0
    geometry, materials = read_geometry(tmp / FIELD)
    solid, _ = read_geometry(tmp / COLLISION)
    gate = GATE_SIDES[0].lerp(GATE_SIDES[1], 0.452)
    positions = [Vector((3, 10, 6)), Vector((3, 8, 4)), Vector((3.25, 5.75, 2.04)), gate,
                 Vector((3.8, 4.3, 0.7)), center]
    ids = ["Approach", "LineUp", "GateEnter", "GateMid", "GateExit", "PhotoStation"]
    legs = []
    for n, (a, b) in enumerate(zip(positions, positions[1:])):
        length = (b-a).length
        steps = math.ceil(length / STEP)
        minimum = min(min(geometry.find_nearest(a.lerp(b, i / steps))[3],
                          solid.find_nearest(a.lerp(b, i / steps))[3]) for i in range(steps + 1))
        # 点到表面的距离为 1-Lipschitz；两个采样点之间最多再减半个步长。
        lower = minimum - length / (2 * steps)
        assert lower >= RADIUS + 1.0, (ids[n], lower)
        legs.append({"from": ids[n], "to": ids[n+1], "length_m": round(length, 5),
                     "samples": steps + 1, "center_clearance_lower_bound_m": round(lower, 5)})
    assert legs[-1]["center_clearance_lower_bound_m"] >= 1.67057 + 0.5
    gate_width = 0.0
    walls = []
    for point, name in zip(GATE_SIDES, ("IceGateLeft", "IceGateRight")):
        hit, _, i, distance = geometry.ray_cast(gate, (point-gate).normalized(), 10)
        assert hit is not None and materials[i][0] == name, (name, i)
        gate_width += distance
        walls.append({"node": name, "surface_gltf_m": gltf(hit)})
    hit, normal, hit_index, distance = geometry.ray_cast(lens, direction, 3.5)
    assert hit is not None and (hit-target).length < 0.002 and materials[hit_index] == ("IceShard1", "MI_IceFracture")
    assert 0.5 <= distance <= 3.5
    right = direction.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(direction).normalized()
    for x in range(-2, 3):
        for y in range(-2, 3):
            aim = (direction + right * math.tan(math.radians(x)) + up * math.tan(math.radians(y))).normalized()
            _, _, index, _ = geometry.ray_cast(lens, aim, 3.5)
            assert index is not None and materials[index] == materials[hit_index]
    wrong_aim = (direction - right * math.tan(math.radians(6))).normalized()
    _, _, wrong_index, _ = geometry.ray_cast(lens, wrong_aim, 3.5)
    assert materials[wrong_index] == ("IceShard1", "MI_IceCrust")
    assert geometry.ray_cast(hit + 0.005 * toward_sun, toward_sun, 600)[0] is None
    assert normal.dot(toward_sun) > 0
    fill_direction = (lens-hit).normalized()
    assert geometry.ray_cast(hit + 0.005 * fill_direction, fill_direction, distance - 0.005)[0] is None
    barrier, _, _, barrier_d = solid.ray_cast(center, direction, (target-center).length)
    assert barrier is not None and barrier_d < (target-center).length
    assert (lens-center).length < RADIUS
    lens_free = min(geometry.find_nearest(lens)[3], solid.find_nearest(lens)[3])
    assert lens_free > SAFETY
    result = {
        "schema": 1, "units": "metre", "coordinate_system": "glTF Y-up (x,y,z)=(Blender x,z,-y)",
        "global_display": {"file": GLOBAL, "equatorial_radius_scene_units": 10,
                           "metres_per_display_unit": 6026800},
        "field": FIELD, "body_collision": COLLISION, "probe_radius_m": RADIUS,
        "required_hull_clearance_m": SAFETY, "max_sample_spacing_m": STEP,
        "waypoints": [{"id": key, "center_gltf_m": gltf(p)} for key, p in zip(ids, positions)],
        "segments": legs, "gate_walls": walls, "gate_section_width_m": round(gate_width, 5),
        "gate_order": ["GateEnter", "GateExit"], "gate_trigger_radius_m": 0.55,
        "camera": {"gltf_m": gltf(lens), "forward_gltf": gltf(direction),
                   "forward_offset_from_body_m": 0.65, "nearest_surface_m": round(lens_free, 5),
                   "first_hit_node": materials[hit_index][0],
                   "first_hit_material": materials[hit_index][1], "hit_gltf_m": gltf(hit),
                   "distance_m": round(distance, 5), "body_barrier_hit_m": round(barrier_d, 5)},
        "lighting": {"toward_sun_gltf": gltf(toward_sun), "surface_normal_gltf": gltf(normal),
                     "sun_view_angle_deg": round(math.degrees(direction.angle(toward_sun)), 3),
                     "unobstructed_probe_fill": True},
        "control_shot": {"camera_forward_gltf": gltf(wrong_aim), "angle_deg": round(math.degrees(direction.angle(wrong_aim)), 3), "hit_node": materials[wrong_index][0],
                         "hit_material": materials[wrong_index][1], "expected_pass": False},
    }
    (tmp / ROUTE).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("碰撞和可见断面已验证", min(s["center_clearance_lower_bound_m"] for s in legs), distance)


with tempfile.TemporaryDirectory(dir=OUT) as directory:
    temp = Path(directory)
    run(temp)
    for name in (GLOBAL, FIELD, COLLISION, ROUTE):
        output = OUT / name
        if not output.exists() or (temp / name).read_bytes() != output.read_bytes():
            (temp / name).replace(output)
