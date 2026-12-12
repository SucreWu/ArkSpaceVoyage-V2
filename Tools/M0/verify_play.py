"""从已开始游戏的世界核验 M0 关卡、机位和碰撞。"""

import json
import math
import os
from pathlib import Path

import unreal as ue


PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
DERIVED = PROJECT / "ArtSource/Derived/M0"
SAFE_NDC = 0.85


def find_actor(world, tag):
    actors = ue.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(actors) != 1:
        raise RuntimeError("锚点必须唯一：" + tag)
    return actors[0]


def hit_details(hit):
    if hit is None:
        return None
    # 此版 UE 的 HitResult.to_dict() 使用原生 BreakHitResult 输出的命名字段。
    fields = hit.to_dict()
    actor = fields["hit_actor"]
    component = fields["hit_component"]
    if not fields["blocking_hit"] or actor is None or component is None:
        raise RuntimeError("命中结果缺少实际阻挡物或组件")
    details = {
        "tags": [str(tag) for tag in actor.tags],
        "distance_cm": round(fields["distance"], 3),
        "impact_cm": list(fields["impact_point"].to_tuple()),
        "impact_normal": list(fields["impact_normal"].to_tuple()),
        "profile": str(component.get_collision_profile_name()),
    }
    face_index = fields["face_index"]
    if face_index >= 0:
        material, section = component.get_material_from_collision_face_index(face_index)
        if material:
            slots = [str(name) for index, name in enumerate(component.get_material_slot_names())
                     if component.get_material(index) == material]
            details.update(material=material.get_name(), section=section, face_index=face_index, slots=slots)
    return details


def visibility_trace(world, start, end, ignored=()):
    hit = ue.SystemLibrary.line_trace_single(
        world, start, end, ue.TraceTypeQuery.ECC_VISIBILITY, True, list(ignored), ue.DrawDebugTrace.NONE
    )
    return hit_details(hit)


def hull_hit(world, start, end, radius_cm, ignored=()):
    hit = ue.SystemLibrary.sphere_trace_single_by_profile(
        world, start, end, radius_cm, "Pawn", False, list(ignored), ue.DrawDebugTrace.NONE
    )
    return hit_details(hit)


def movement_collision(actors):
    meshes = {}
    for actor in actors:
        mesh = actor.static_mesh_component.static_mesh
        # 游戏运行态下编辑器蛇形别名不可用，按反射中的原始名称读取简单形状。
        setup = mesh.get_editor_property("BodySetup")
        flag = setup.get_editor_property("CollisionTraceFlag")
        geom = setup.get_editor_property("AggGeom")
        shapes = {key: len(geom.get_editor_property(key)) for key in ("BoxElems", "SphereElems", "SphylElems", "ConvexElems")}
        meshes[mesh.get_name()] = {"flag": str(flag), "shapes": shapes,
                                   "valid": flag != ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE and any(shapes.values())}
    return {"meshes": meshes, "valid": bool(meshes) and all(m["valid"] for m in meshes.values())}


def rendered_dimensions(actors):
    # 静态网格的扩展包围盒可能包含凸包外延，舰体尺寸取实际渲染 LOD0 的世界坐标顶点。
    boxes = []
    lod = ue.GeometryScriptMeshReadLOD(lod_type=ue.GeometryScriptLODType.RENDER_DATA, lod_index=0)
    for actor in actors:
        component = actor.static_mesh_component
        mesh, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
            component.static_mesh, ue.DynamicMesh(), ue.GeometryScriptCopyMeshFromAssetOptions(), lod
        )
        if outcome != ue.GeometryScriptOutcomePins.SUCCESS:
            raise RuntimeError("无法读取可见网格的渲染 LOD0：" + component.static_mesh.get_name())
        ue.GeometryScript_MeshTransforms.transform_mesh(mesh, component.get_world_transform())
        boxes.append(ue.GeometryScript_MeshQueries.get_mesh_bounding_box(mesh))
    return [round((max(getattr(box.max, axis) for box in boxes) - min(getattr(box.min, axis) for box in boxes)) / 100, 3)
            for axis in ("x", "y", "z")]


def check_mooring(world):
    ship = ue.GameplayStatics.get_all_actors_with_tag(world, "E04_Moonship")
    if not ship:
        raise RuntimeError("母港缺少月舰外形。")
    others = [actor for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor) if actor not in ship]
    start = find_actor(world, "E04_BridgeBase").get_actor_location()
    tip = find_actor(world, "E04_BridgeTip").get_actor_location()
    face = find_actor(world, "E04_DockFace").get_actor_location()
    collision = movement_collision(ship)
    dock_gap = (face - tip).length()
    forward = (face - tip).normal()
    clearance = hull_hit(world, start, tip, 220, others)
    near_dock = hull_hit(world, tip, face + forward * 220, 220, others)
    contact = visibility_trace(world, tip, face + forward * 100, others)
    spans = rendered_dimensions(ship)
    docking_file = "LayerSurveyDocking.json" if any(actor.actor_has_tag("Layer_Dock06") for actor in ship) else "V7_Docking.json"
    source = json.loads((DERIVED / "E04" / docking_file).read_text(encoding="utf-8"))
    dimensions_match = all(abs(a - b) <= 0.5 for a, b in zip(spans, source["size_wingspan_length_height_m"]))
    # 天文尺度门禁：确保母港背景地球保持真实轨道巨尺度（半径 ≥10 km，表面距母港 ≥15 km），杜绝 510m 小弹珠回归。
    earth_orbital = find_actor(world, "E04_EarthOrbital")
    earth_radius_m = round(earth_orbital.get_actor_scale3d().x, 1)
    earth_surface_dist_m = round(earth_orbital.get_actor_location().length() / 100.0 - earth_radius_m, 1)
    orbital_scale_ok = (earth_radius_m >= 10000.0 and earth_surface_dist_m >= 15000.0)
    checks = {
        "no_station_or_gangway": not any(
            actor.actor_has_tag(tag) for actor in others for tag in ("E04_Station", "F01_Station", "E04_Gangway")
        ),
        "simple_movement": collision["valid"],
        "rendered_dimensions": dimensions_match,
        "orbital_earth_scale": orbital_scale_ok,
        "clear_until_bridge_tip": clearance is None,
        "blocked_beyond_bridge_tip": bool(near_dock and "E04_Moonship" in near_dock["tags"] and near_dock["distance_cm"] > 0),
        "dock_face_and_gap": bool(contact and source["dock"]["node"] in contact["tags"]
                                  and abs(dock_gap - 300) <= 2 and abs(contact["distance_cm"] - dock_gap) <= 2),
    }
    return {
        "ship_dimensions_m": spans,
        "earth_radius_m": earth_radius_m,
        "earth_surface_dist_m": earth_surface_dist_m,
        "bridge_envelope_220cm": clearance,
        "dock_hull_counterexample": near_dock,
        "bridge_tip_gap_cm": round(dock_gap, 3),
        "movement_collision": collision,
        "dock_face": contact,
        "checks": checks, "passed": all(checks.values()),
    }


def earth_capture(world, camera, earth, expected_angle):
    view = camera.get_component_by_class(ue.CameraComponent).get_camera_view(0)
    _, _, matrix = ue.GameplayStatics.get_view_projection_matrix(view)
    origin = camera.get_actor_location()
    center, extent = earth.get_actor_bounds(False)
    radius = min(extent.x, extent.y, extent.z)
    distance = (center - origin).length()
    direction = (center - origin).normal()
    side = direction.cross(ue.Vector(0, 0, 1)).normal()
    vertical = side.cross(direction).normal()
    # 球面轮廓是视线切圆，用真实关卡中地球网格的尺寸生成中心和盘边采样点。
    ring_center = center - direction * (radius * radius / distance)
    ring_radius = radius * math.sqrt(1 - (radius / distance)**2)
    points = [center]
    for i in range(32):
        angle = math.tau * i / 32
        points.append(ring_center + (side * math.cos(angle) + vertical * math.sin(angle)) * ring_radius)
    ndc = []
    blockers = []
    for point in points:
        projected = matrix.transform_position(point)
        ndc.append(None if projected.w <= 0 else [projected.x / projected.w, projected.y / projected.w])
        blockers.append(visibility_trace(world, origin, point))
    in_frame = all(xy is not None and max(map(abs, xy)) <= SAFE_NDC for xy in ndc)
    angular_diameter = math.degrees(2 * math.asin(radius / distance))
    visible = not earth.get_editor_property("bHidden") and earth.static_mesh_component.is_visible()
    return {
        "anchor": earth.get_name(), "ndc_center": ndc[0],
        "max_abs_ndc": max((max(map(abs, xy)) for xy in ndc if xy is not None), default=None),
        "behind_camera_count": sum(xy is None for xy in ndc),
        "samples": len(points), "visible_mesh": visible, "in_safe_frame": in_frame, "angular_diameter_deg": round(angular_diameter, 5),
        "safe_ndc_limit": SAFE_NDC,
        "ridge_hits": sum(hit is not None and "E06_Ridge" in hit["tags"] for hit in blockers),
        "clear_samples": blockers.count(None),
        "accepted": bool(visible and in_frame and abs(angular_diameter - expected_angle) <= 0.05
                         and all(hit is None for hit in blockers)),
    }


def check_moon(world):
    route = json.loads((DERIVED / "E06/E06_Route.json").read_text(encoding="utf-8-sig"))
    probe_radius = 100 * (route["probe_radius_m"] + route["required_extra_margin_m"])
    earth = find_actor(world, "EarthDisc")
    covered = find_actor(world, "E06_Covered")
    revealed = find_actor(world, "E06_Revealed")
    first = covered.get_actor_location()
    last = revealed.get_actor_location()
    expected_angle = route["earth_angular_diameter_deg"]
    forward = ue.Vector(*route["camera_forward_ue"])
    anchor_errors = {}
    for camera, tag in ((covered, "E06_Covered"), (revealed, "E06_Revealed")):
        location_error = (camera.get_actor_location() - ue.Vector(*route["anchors_ue_cm"][tag])).length()
        direction_cosine = max(-1, min(1, camera.get_actor_forward_vector().dot(forward)))
        view = camera.get_component_by_class(ue.CameraComponent).get_camera_view(0)
        anchor_errors[tag] = {
            "location_cm": round(location_error, 4),
            "direction_deg": round(math.degrees(math.acos(direction_cosine)), 4),
            "fov_deg": round(abs(view.fov - route["camera_horizontal_fov_deg"]), 4),
        }
    cameras_match = all(error["location_cm"] <= 1 and error["direction_deg"] <= 0.1
                        and error["fov_deg"] <= 0.1 for error in anchor_errors.values())
    before = earth_capture(world, covered, earth, expected_angle)
    after = earth_capture(world, revealed, earth, expected_angle)
    rotation = revealed.get_actor_rotation()
    try:
        # 让地球中心仍在安全区，但部分盘边越界，验证没有只检查中心。
        view = revealed.get_component_by_class(ue.CameraComponent).get_camera_view(0)
        vertical_tangent = math.tan(math.radians(view.fov * 0.5)) / view.aspect_ratio
        pitch_step = math.degrees(math.atan(0.80 * vertical_tangent))
        edge = ue.Rotator(roll=rotation.roll, pitch=rotation.pitch + pitch_step, yaw=rotation.yaw)
        revealed.set_actor_rotation(edge, True)
        clipped = earth_capture(world, revealed, earth, expected_angle)
        revealed.set_actor_rotation(rotation, True)
        # 将地球移出同一取景位的视野；通往真实地球的射线仍然畅通。
        away = revealed.get_actor_right_vector()
        revealed.set_actor_rotation(ue.MathLibrary.find_look_at_rotation(last, last + away), True)
        offscreen = earth_capture(world, revealed, earth, expected_angle)
    finally:
        revealed.set_actor_rotation(rotation, True)
    collision = movement_collision(ue.GameplayStatics.get_all_actors_with_tag(world, "BodyBarrier"))
    travel = hull_hit(world, first, last, probe_radius)
    ground = hull_hit(world, first, first - ue.Vector(0, 0, 1000), probe_radius)
    checks = {
        "simple_movement": collision["valid"],
        "calibrated_cameras": cameras_match,
        "ridge_covers_disc": before["in_safe_frame"] and before["ridge_hits"] == before["samples"] and not before["accepted"],
        "full_disc_visible": after["accepted"],
        "offscreen_rejected": (not offscreen["in_safe_frame"] and not offscreen["accepted"]
                               and offscreen["clear_samples"] == offscreen["samples"]),
        "clipped_rim_rejected": bool(clipped["ndc_center"] and max(map(abs, clipped["ndc_center"])) <= SAFE_NDC
                                    and not clipped["in_safe_frame"] and not clipped["accepted"]
                                    and clipped["clear_samples"] == clipped["samples"]),
        "travel_clear": travel is None,
        "ground_blocks": bool(ground and ground["profile"] == "ProbeBarrier" and "E06_GroundSweep" in ground["tags"]),
    }
    return {
        "covered": before,
        "revealed": after,
        "offscreen_counterexample": offscreen,
        "clipped_limb_counterexample": clipped,
        "route_camera_errors": anchor_errors,
        "travel_sweep_150cm": travel,
        "ground_counterexample": ground,
        "movement_collision": collision,
        "checks": checks, "passed": all(checks.values()),
    }


def gltf_vector(point, scale=1):
    x, y, z = point
    return ue.Vector(scale * x, scale * z, scale * y)


def on_material(hit, node, material):
    return bool(hit and node in hit["tags"] and hit.get("material") == material and material in hit.get("slots", ()))


def ice_lighting(world, target, route):
    if not target:
        return {"passed": False}
    fill_actor = find_actor(world, "K09_ProbeFill")
    fill = fill_actor.get_component_by_class(ue.SpotLightComponent)
    source = fill.get_world_location()
    surface = ue.Vector(*target["impact_cm"])
    incoming = (surface - source).normal()
    angle = math.degrees(math.acos(max(-1, min(1, fill.get_forward_vector().dot(incoming)))))
    distance = (surface - source).length()
    cone = fill.get_editor_property("OuterConeAngle")
    reach = fill.get_editor_property("AttenuationRadius")
    intensity = fill.get_editor_property("Intensity")
    sun, = ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight)
    toward_sun = gltf_vector(route["lighting"]["toward_sun_gltf"]).normal()
    alignment = -sun.get_actor_forward_vector().dot(toward_sun)
    sun_error = math.degrees(math.acos(max(-1, min(1, alignment))))
    clear = visibility_trace(world, source, surface - incoming * 0.5) is None
    lit_side = -ue.Vector(*target["impact_normal"]).dot(incoming) > 0
    return {"fill_range_cm": round(distance, 3), "attenuation_radius_cm": reach, "intensity": intensity,
            "spot_angle_deg": round(angle, 3), "outer_cone_deg": cone, "path_clear": clear,
            "lit_side": lit_side, "sun_direction_error_deg": round(sun_error, 4),
            "passed": bool(not fill_actor.get_editor_property("bHidden") and fill.is_visible() and intensity > 0 and angle <= cone and distance < reach
                           and clear and lit_side and sun_error <= 1)}


def check_ice(world):
    route = json.loads((DERIVED / "K09/K09_Route.json").read_text(encoding="utf-8-sig"))
    shot, control = route["camera"], route["control_shot"]
    points = []
    for waypoint in route["waypoints"]:
        actual = find_actor(world, waypoint["id"]).get_actor_location()
        if (actual - gltf_vector(waypoint["center_gltf_m"], 100)).length() > 1:
            raise RuntimeError("实际航点与最新派生路线相差超过 1 厘米：" + waypoint["id"])
        points.append(actual)
    camera = find_actor(world, "K09_Fracture")
    eye, forward = camera.get_actor_location(), camera.get_actor_forward_vector()
    if (eye - gltf_vector(shot["gltf_m"], 100)).length() > 1 or forward.dot(gltf_vector(shot["forward_gltf"])) < 0.9999:
        raise RuntimeError("实际取景机位或镜头朝向与最新路线不同")
    photo = visibility_trace(world, eye, eye + forward * 500)
    wrong_forward = gltf_vector(control["camera_forward_gltf"]).normal()
    wrong = visibility_trace(world, eye, eye + wrong_forward * 500)
    turn = math.degrees(math.acos(max(-1, min(1, forward.dot(wrong_forward)))))
    material_pass = on_material(photo, shot["first_hit_node"], "MI_IceFracture")
    light = ice_lighting(world, photo, route)
    wrong_shot_pass = on_material(wrong, shot["first_hit_node"], "MI_IceFracture")
    # 必须实际命中同一冰块的外壳；打空或碰到别的冰块也不能证明材质反例成立。
    material_negative = on_material(wrong, shot["first_hit_node"], "MI_IceCrust") and not wrong_shot_pass
    route_materials_match = (shot["first_hit_material"] == "MI_IceFracture" and control["hit_material"] == "MI_IceCrust"
                             and control["hit_node"] == shot["first_hit_node"] and control["expected_pass"] is False)
    radius_cm = 100 * (route["probe_radius_m"] + route["required_hull_clearance_m"])
    path = [hull_hit(world, a, b, radius_cm) for a, b in zip(points, points[1:])]
    sealed = hull_hit(world, points[-1], points[-1] + forward * 500, radius_cm)
    collision = movement_collision(ue.GameplayStatics.get_all_actors_with_tag(world, "BodyBarrier"))
    checks = {
        "simple_movement": collision["valid"],
        "lighting": light["passed"],
        "fracture_first_hit": material_pass and abs(photo["distance_cm"] - 100 * shot["distance_m"]) <= 1,
        "same_ice_crust_rejected": route_materials_match and material_negative,
        "actual_control_angle": abs(turn - control["angle_deg"]) <= 0.05 and abs(turn - 6) <= 0.05,
        "corridor_clear": not any(path),
        "fracture_sealed": bool(sealed and sealed["profile"] == "ProbeBarrier" and "Body_MainSealed" in sealed["tags"]),
    }
    return {
        "face": photo,
        "lighting": light,
        "wrong_material": wrong, "control_angle_deg": round(turn, 4),
        "fracture_accepted": material_pass, "crust_accepted_as_fracture": wrong_shot_pass,
        "path_sweeps_150cm": path,
        "movement_collision": collision,
        "sealed_counterexample": sealed,
        "checks": checks, "passed": all(checks.values()),
    }


map_name = os.environ["ARK_M0_LEVEL"]
world = ue.find_object(None, f"/Game/Voyage/Maps/{map_name}.{map_name}")
if world is None:
    raise RuntimeError("未加载指定关卡：" + map_name)
controller = ue.GameplayStatics.get_player_controller(world, 0)
if controller is None or controller.get_view_target() is None or not isinstance(controller.get_view_target(), (ue.Pawn, ue.CameraActor)):
    raise RuntimeError("游戏世界未接管启动相机：" + map_name)
if map_name == "E06_Ridge":
    result = check_moon(world)
elif map_name == "K09_IceField":
    result = check_ice(world)
elif map_name == "E04_Mooring":
    result = check_mooring(world)
else:
    raise RuntimeError("未定义的核验关卡：" + map_name)
result["map"] = map_name
result["active_camera"] = controller.get_view_target().get_name()
Path(os.environ["ARK_M0_REPORT"]).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
ue.log("关卡实跑核验：" + str(result["passed"]))
