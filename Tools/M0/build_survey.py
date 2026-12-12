import json
import math
import sys
from pathlib import Path
import unreal as ue

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from build_earth_hd import ensure_earth_hd_materials, sun_to_dir_from_rotator
from build_maps import set_camera_lens
from build_skybox import spawn_space_environment
from m0_assets import DERIVED, import_meshes
from m0_collision import configure_collision


actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
save = ue.EditorLoadingAndSavingUtils
zero = ue.Vector(0, 0, 0)


def place(asset, kind, location=zero, scale=1.0):
    actor = actors.spawn_actor_from_class(ue.StaticMeshActor, location)
    actor.set_actor_label(asset.get_name())
    actor.set_editor_property("tags", [kind, asset.get_name()])
    component = actor.static_mesh_component
    component.set_static_mesh(asset)
    actor.set_actor_scale3d(ue.Vector(scale, scale, scale))
    if kind == "EarthDisc":
        component.set_collision_profile_name("NoCollision")
        return actor
    configure_collision(asset, kind)
    if kind == "BodyBarrier":
        component.set_collision_profile_name("ProbeBarrier")
        actor.set_actor_hidden_in_game(True)
        component.set_visibility(False, True)
        component.set_hidden_in_game(True)
        component.set_cast_shadow(False)
    else:
        component.set_collision_profile_name("SurveySurface")
    return actor


def camera(label, position, forward, fov, exposure_bias=1.0):
    rotation = ue.MathLibrary.find_look_at_rotation(zero, forward)
    actor = actors.spawn_actor_from_class(ue.CameraActor, position, rotation)
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [label])
    # 不锁定 PLAYER0，由 AArkCameraPawn 接管真实可玩操控；保留定标相机供自动化测试与复位使用。
    set_camera_lens(actor, fov, exposure_bias)
    return actor


def add_light(rotation, intensity=4.0):
    light = actors.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(0, 0, 25000), rotation)
    light.set_actor_label("太阳主光")
    comp = light.get_component_by_class(ue.DirectionalLightComponent)
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_intensity(intensity)
    comp.set_light_color(ue.LinearColor(1.0, 0.97, 0.92, 1.0))


def probe_fill(position, forward):
    rotation = ue.MathLibrary.find_look_at_rotation(zero, forward)
    light = actors.spawn_actor_from_class(ue.SpotLight, position, rotation)
    light.set_actor_label("观察机断面补光")
    light.set_editor_property("tags", ["K09_ProbeFill"])
    component = light.get_component_by_class(ue.SpotLightComponent)
    component.set_mobility(ue.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity_units", ue.LightUnits.CANDELAS)
    component.set_intensity(7.0)
    component.set_attenuation_radius(450.0)
    component.set_inner_cone_angle(15.0)
    component.set_outer_cone_angle(32.0)
    component.set_cast_shadows(False)


def gltf(values, length_scale=100):
    return ue.Vector(values[0] * length_scale, values[2] * length_scale, values[1] * length_scale)


def enu(values, length_scale=100):
    return ue.Vector(values[0] * length_scale, -values[1] * length_scale, values[2] * length_scale)


def path_point(label, position):
    actor = actors.spawn_actor_from_class(ue.TargetPoint, position)
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [label])


def level(station, map_name):
    world = save.new_blank_map(False)
    if station == "E06":
        spawn_space_environment(
            actors,
            sky_scale=12000.0,
            sky_rotation=ue.Rotator(pitch=10.0, yaw=20.0, roll=12.0),
            skylight_intensity=0.85,
            skylight_color=(0.70, 0.80, 0.95),
            lower_hemi_color=(0.04, 0.042, 0.048),
            exposure_bias=0.75,
            bloom_intensity=0.30,
        )
        route = json.loads((DERIVED / station / "E06_Route.json").read_text(encoding="utf-8-sig"))
        for item in import_meshes(station, "E06_Ridge"):
            place(item, "SurveySurface")
        for item in import_meshes(station, "E06_Collision"):
            place(item, "BodyBarrier")
        forward = enu(route["camera_forward_enu"], 1)
        start = enu(route["anchors_enu_m"]["E06_Covered"])
        end = enu(route["anchors_enu_m"]["E06_Revealed"])
        distance = route["earth_render"]["preview_distance_m"]
        radius = math.tan(math.radians(route["earth_angular_diameter_deg"] / 2)) * distance
        mat_earth_surf, _, _ = ensure_earth_hd_materials(sun_to_dir=sun_to_dir_from_rotator(-31.0, 55.0))
        for item in import_meshes(station, "E06_Earth"):
            ea = place(item, "EarthDisc", start + forward * (100 * distance), radius)
            ea.static_mesh_component.set_material(0, mat_earth_surf)
        camera("E06_Covered", start, forward, route["camera_horizontal_fov_deg"], 0.75)
        camera("E06_Revealed", end, forward, route["camera_horizontal_fov_deg"], 0.75)
        ps = actors.spawn_actor_from_class(
            ue.PlayerStart, start, ue.MathLibrary.find_look_at_rotation(zero, forward)
        )
        ps.set_actor_label("E06_ProbeStart")
        add_light(ue.Rotator(pitch=-31, yaw=55, roll=0), 3.8)
    else:
        spawn_space_environment(
            actors,
            sky_scale=28000.0,
            sky_rotation=ue.Rotator(pitch=-18.0, yaw=125.0, roll=25.0),
            skylight_intensity=0.75,
            skylight_color=(0.68, 0.80, 0.98),
            lower_hemi_color=(0.03, 0.045, 0.075),
            exposure_bias=0.0,
            bloom_intensity=0.32,
        )
        route = json.loads((DERIVED / station / "K09_Route.json").read_text(encoding="utf-8-sig"))
        for item in import_meshes(station, "K09_IceField"):
            place(item, "SurveySurface")
        for item in import_meshes(station, "K09_Collision"):
            place(item, "BodyBarrier")
        # 接入真实土星本体与光环作为远距离巨尺度轨道地标（沿 K09 进场视线 2.2 km 外居中呈现，观察机受 120m 航区边界约束无法飞近穿模）。
        saturn_origin = ue.Vector(28000, 165000, -138000)
        saturn_rot = ue.Rotator(pitch=22.0, yaw=-26.0, roll=18.0)
        for item in import_meshes(station, "S10_Saturn"):
            s_actor = actors.spawn_actor_from_class(ue.StaticMeshActor, saturn_origin, saturn_rot)
            s_actor.set_actor_label(item.get_name())
            s_actor.set_editor_property("tags", ["SaturnBackdrop", item.get_name()])
            s_actor.set_actor_scale3d(ue.Vector(38.0, 38.0, 38.0))
            sc = s_actor.static_mesh_component
            sc.set_static_mesh(item)
            sc.set_collision_profile_name("NoCollision")
            sc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            sc.set_cast_shadow(False)
            sc.set_editor_property("bounds_scale", 4.0)
        points = [gltf(point["center_gltf_m"]) for point in route["waypoints"]]
        for point, location in zip(route["waypoints"], points):
            path_point(point["id"], location)
        camera("K09_Approach", points[0], points[3] - points[0], 68, 0.0)
        lens = gltf(route["camera"]["gltf_m"])
        forward = gltf(route["camera"]["forward_gltf"], 1)
        camera("K09_Fracture", lens, forward, 58, 0.0)
        ps = actors.spawn_actor_from_class(
            ue.PlayerStart, points[0], ue.MathLibrary.find_look_at_rotation(zero, points[3] - points[0])
        )
        ps.set_actor_label("K09_ProbeStart")
        towards_sun = gltf(route["lighting"]["toward_sun_gltf"], 1)
        add_light(ue.MathLibrary.find_look_at_rotation(zero, -towards_sun), 4.0)
        probe_fill(lens, forward)
    if not save.save_map(world, "/Game/Voyage/Maps/" + map_name):
        raise RuntimeError("样段关卡保存失败：" + map_name)
    ue.log("已建立样段 {}，含 {} 个演员。".format(map_name, len(actors.get_all_level_actors())))


level("E06", "E06_Ridge")
level("K09", "K09_IceField")
