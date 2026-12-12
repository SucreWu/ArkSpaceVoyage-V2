"""构建 M1 剩余三个核心勘察机制关卡（全高清 90+ FPS 移动优化版）：
1. /Game/Voyage/Maps/S15_TitanRadar  (P3: 土卫六 K25 丽姬亚海 · 可见光厚金橙甲烷霾 -> SAR 雷达穿透显影)
2. /Game/Voyage/Maps/G04_OrionRelay  (P4: 猎户座 M42 2K Hubble 弧幕 + 暗尘脊遮挡体 + 3 枚中继航标布网)
3. /Game/Voyage/Maps/X09_Lensing     (P5: SMACS 0723 4K JWST 官方深场 + 精确像素配准镂空瞄准环 A/B/C)
"""

import json
import sys
from pathlib import Path
import unreal as ue

_TOOLS = Path(__file__).resolve().parent.parent
for d in (_TOOLS / "M0", _TOOLS / "M1"):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from build_maps import set_camera_lens
from build_skybox import spawn_space_environment
from m1_common import (
    DERIVED_M0,
    DERIVED_M1,
    REGISTRY,
    ensure_k25_dynamic_materials,
    ensure_simple_emissive_material,
    ensure_unlit_texture_material,
    import_glb_hd,
    import_png_hd,
)


def gltf_to_ue(pt, scale_cm=100.0):
    return ue.Vector(pt[0] * scale_cm, pt[2] * scale_cm, pt[1] * scale_cm)


def build_s15_titan_radar():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    spawn_space_environment(
        actors,
        sky_scale=120000.0,
        sky_rotation=ue.Rotator(pitch=12.0, yaw=80.0, roll=18.0),
        skylight_intensity=1.2,
        skylight_color=(0.95, 0.72, 0.42),
        lower_hemi_color=(0.14, 0.08, 0.03),
        exposure_bias=0.20,
        bloom_intensity=0.35,
    )

    sun = actors.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(0, 0, 50000), ue.Rotator(pitch=-38.0, yaw=35.0, roll=0.0))
    sun.set_actor_label("TitanSunLight")
    sc = sun.get_component_by_class(ue.DirectionalLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("forward_shading_priority", 1)
    sc.set_intensity(3.4)
    sc.set_light_color(ue.LinearColor(1.0, 0.84, 0.58, 1.0))

    # 1. K25 三维丽姬亚海极地湖盆
    k25_scale = 50.0
    shore_meshes = import_glb_hd(DERIVED_M0 / "K25" / "K25_Shore.glb", "K25")
    for m in shore_meshes:
        a = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
        a.set_actor_label(m.get_name())
        a.set_editor_property("tags", ["K25_Shore", m.get_name()])
        a.set_actor_scale3d(ue.Vector(k25_scale, k25_scale, k25_scale))
        comp = a.static_mesh_component
        comp.set_static_mesh(m)
        comp.set_collision_profile_name("SurveySurface")
        comp.set_cast_shadow(False)

    # 2. K25 Cassini SAR 雷达层 + 借用土卫六自身 2K 金橙云纹理作为可见光浓霾层
    radar_meshes = import_glb_hd(DERIVED_M0 / "K25" / "K25_Radar.glb", "K25")
    titan_meshes = import_glb_hd(DERIVED_M1 / "Solar" / "S15_Titan.glb", "Solar")
    ar = ue.AssetRegistryHelpers.get_asset_registry()
    ar.scan_paths_synchronous(["/Game/Voyage/K25/K25_Radar", "/Game/Voyage/Solar/S15_Titan"], True)
    radar_tex = None
    for entry in ar.get_assets_by_path("/Game/Voyage/K25/K25_Radar", recursive=True):
        if str(entry.asset_class_path.asset_name) == "Texture2D":
            radar_tex = entry.get_asset()
            break
    titan_haze_tex = None
    for entry in ar.get_assets_by_path("/Game/Voyage/Solar/S15_Titan", recursive=True):
        if str(entry.asset_class_path.asset_name) == "Texture2D":
            titan_haze_tex = entry.get_asset()
            break
    if radar_tex is None:
        raise RuntimeError("未找到 K25_Radar 雷达纹理")
    mat_radar, mat_haze = ensure_k25_dynamic_materials(radar_tex, haze_tex=titan_haze_tex)

    for m in radar_meshes:
        a = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 5200.0))
        a.set_actor_label("K25_RadarOverlay")
        a.set_editor_property("tags", ["K25_RadarOverlay"])
        a.set_actor_scale3d(ue.Vector(k25_scale, k25_scale, k25_scale))
        comp = a.static_mesh_component
        comp.set_static_mesh(m)
        comp.set_material(0, mat_radar)
        comp.set_collision_profile_name("NoCollision")
        comp.set_cast_shadow(False)

    # 3. 覆盖整片极地湖盆上空的双层金橙甲烷浓霾（可见光 0.96 浓雾彻底笼罩，切 SAR 雷达丝滑穿透显现湖岸）
    plane_mesh = ue.load_asset("/Engine/BasicShapes/Plane")
    for idx, z_off in enumerate((32000.0, 58000.0)):
        haze = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, z_off), ue.Rotator(0, idx * 45.0, 0))
        haze.set_actor_label(f"K25_MethaneHaze_{idx}")
        haze.set_editor_property("tags", ["K25_MethaneHaze"])
        haze.set_actor_scale3d(ue.Vector(6500.0, 6500.0, 1.0))
        hc = haze.static_mesh_component
        hc.set_static_mesh(plane_mesh)
        hc.set_material(0, mat_haze)
        hc.set_collision_profile_name("NoCollision")
        hc.set_cast_shadow(False)

    # 4. 远景土卫六全球金橙大气地平线
    titan_center = ue.Vector(0.0, 2600000.0, -900000.0)
    for m in titan_meshes:
        t = actors.spawn_actor_from_class(ue.StaticMeshActor, titan_center, ue.Rotator(pitch=10, yaw=18, roll=16))
        t.set_actor_label("S15_TitanHorizon")
        t.set_editor_property("tags", ["S15_TitanHorizon"])
        t.set_actor_scale3d(ue.Vector(1400.0, 1400.0, 1400.0))
        tc = t.static_mesh_component
        tc.set_static_mesh(m)
        tc.set_collision_profile_name("NoCollision")
        tc.set_cast_shadow(False)
        tc.set_editor_property("bounds_scale", 4.0)

    reg = json.loads((DERIVED_M0 / "K25" / "K25_Registration.json").read_text(encoding="utf-8"))
    lake_center = actors.spawn_actor_from_class(ue.TargetPoint, ue.Vector(0, 0, 5200.0))
    lake_center.set_actor_label("K25_LakeCenter")
    lake_center.set_editor_property("tags", ["K25_LakeAnchor", "K25_LakeCenter"])
    for idx, pair in enumerate(reg["shore_control_pairs"]):
        rx, ry = pair["water"]["radar_xy"]
        pos = ue.Vector(rx * k25_scale * 100.0, -ry * k25_scale * 100.0, 5200.0)
        pt = actors.spawn_actor_from_class(ue.TargetPoint, pos)
        pt.set_actor_label(f"K25_Control_{idx}")
        pt.set_editor_property("tags", ["K25_LakeAnchor", f"K25_Control_{idx}"])

    eye = ue.Vector(0.0, -185000.0, 255000.0)
    rot = ue.MathLibrary.find_look_at_rotation(eye, ue.Vector(0.0, 0.0, 5200.0))
    cam = actors.spawn_actor_from_class(ue.CameraActor, eye, rot)
    cam.set_actor_label("S15_DefaultView")
    cam.set_editor_property("tags", ["S15_DefaultView"])
    set_camera_lens(cam, 58.0, 0.20)

    ps = actors.spawn_actor_from_class(ue.PlayerStart, eye, rot)
    ps.set_actor_label("S15_ProbeStart")

    if not levels.save_map(world, "/Game/Voyage/Maps/S15_TitanRadar"):
        raise RuntimeError("S15_TitanRadar 保存失败")
    ue.log("已重建 P3 关卡：/Game/Voyage/Maps/S15_TitanRadar")


def build_g04_orion_relay():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    spawn_space_environment(
        actors,
        sky_scale=60000.0,
        sky_rotation=ue.Rotator(pitch=-14.0, yaw=200.0, roll=16.0),
        skylight_intensity=1.1,
        skylight_color=(0.82, 0.72, 1.0),
        lower_hemi_color=(0.08, 0.04, 0.10),
        exposure_bias=0.35,
        bloom_intensity=0.50,
    )

    sun = actors.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(0, 0, 30000), ue.Rotator(pitch=-30.0, yaw=120.0, roll=0.0))
    sun.set_actor_label("OrionKeyLight")
    sc = sun.get_component_by_class(ue.DirectionalLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("forward_shading_priority", 1)
    sc.set_intensity(2.8)
    sc.set_light_color(ue.LinearColor(0.95, 0.85, 1.0, 1.0))

    g04_scale = 5.0

    # 1. 高帧率 2K Hubble 猎户座大星云环抱曲面背景（1 层零过绘，90+ FPS 兼得震撼 Hubble 实拍星云！）
    t_hubble = import_png_hd(
        DERIVED_M1 / "G04" / "T_G04_HubbleOrion_2K.png",
        "/Game/Voyage/G04/Materials",
        "T_G04_HubbleOrion_2K",
        srgb=True,
        max_size=2048,
    )
    mat_hubble = ensure_unlit_texture_material("/Game/Voyage/G04/Materials", "M_G04_HubbleNebula", t_hubble, brightness=1.08, two_sided=True)
    dome_meshes = import_glb_hd(DERIVED_M1 / "G04" / "G04_HubbleBackdrop.glb", "G04")
    for m in dome_meshes:
        d = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(4200.0, 1400.0, 500.0), ue.Rotator(0.0, 0.0, 0.0))
        d.set_actor_label("G04_HubbleOrionDome")
        d.set_editor_property("tags", ["G04_NebulaVisual"])
        d.set_actor_scale3d(ue.Vector(4.8, 4.8, 4.8))
        dc = d.static_mesh_component
        dc.set_static_mesh(m)
        dc.set_material(0, mat_hubble)
        dc.set_collision_profile_name("NoCollision")
        dc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        dc.set_cast_shadow(False)
        dc.set_editor_property("bounds_scale", 4.0)

    # 2. 独立暗尘脊遮挡几何（G04_DustTrace.glb）：响应 Visibility 射线判遮挡，暗黑紫雾轮廓一目了然
    mat_dust = ensure_simple_emissive_material(
        "/Game/Voyage/G04/Materials",
        "M_G04_DustRidge",
        (0.075, 0.025, 0.105),
        blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
        opacity=0.82,
        two_sided=True,
    )
    dust_meshes = import_glb_hd(DERIVED_M0 / "G04" / "G04_DustTrace.glb", "G04", enforce_never_stream=False)
    for m in dust_meshes:
        setup = m.get_editor_property("body_setup")
        if setup:
            setup.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            REGISTRY.save_loaded_asset(m, False)
        a = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
        a.set_actor_label("G04_DustWall")
        a.set_editor_property("tags", ["G04_DustWall"])
        a.set_actor_scale3d(ue.Vector(g04_scale, g04_scale, g04_scale))
        comp = a.static_mesh_component
        comp.set_static_mesh(m)
        comp.set_material(0, mat_dust)
        comp.set_collision_profile_name("SurveySurface")
        comp.set_cast_shadow(False)

    # 3. 固定入口（青蓝）与固定出口（金橙）信标 + 3 枚绿色绕行建议参考点
    relay_cfg = json.loads((DERIVED_M0 / "G04" / "G04_Relay.json").read_text(encoding="utf-8"))
    mat_entry = ensure_simple_emissive_material("/Game/Voyage/G04/Materials", "M_G04_BeaconEntry", (0.25, 2.4, 3.6))
    mat_exit = ensure_simple_emissive_material("/Game/Voyage/G04/Materials", "M_G04_BeaconExit", (3.6, 2.1, 0.28))
    mat_hint = ensure_simple_emissive_material(
        "/Game/Voyage/G04/Materials", "M_G04_HintRing", (0.28, 1.8, 1.2),
        blend_mode=ue.BlendMode.BLEND_TRANSLUCENT, opacity=0.45, two_sided=True
    )
    sphere_mesh = ue.load_asset("/Engine/BasicShapes/Sphere")

    def spawn_node(tag, key, mat_asset, scale_s=1.4):
        x, y, z = relay_cfg["anchors_ue_cm"][key]
        pos = ue.Vector(x * g04_scale, y * g04_scale, z * g04_scale)
        a = actors.spawn_actor_from_class(ue.StaticMeshActor, pos)
        a.set_actor_label(tag)
        a.set_editor_property("tags", [tag])
        a.set_actor_scale3d(ue.Vector(scale_s, scale_s, scale_s))
        c = a.static_mesh_component
        c.set_static_mesh(sphere_mesh)
        c.set_material(0, mat_asset)
        c.set_collision_profile_name("NoCollision")
        c.set_cast_shadow(False)
        return pos

    entry_pos = spawn_node("G04_Entry", "Entry", mat_entry, 2.1)
    exit_pos = spawn_node("G04_Exit", "Exit", mat_exit, 2.1)
    for key in ("RelayA", "RelayB", "RelayC"):
        spawn_node(f"G04_Guide_{key}", key, mat_hint, 0.95)

    ensure_simple_emissive_material("/Game/Voyage/G04/Materials", "M_G04_RelayNode", (0.35, 3.2, 1.6))
    ensure_simple_emissive_material("/Game/Voyage/G04/Materials", "M_G04_LinkValid", (0.22, 3.0, 1.9))
    ensure_simple_emissive_material("/Game/Voyage/G04/Materials", "M_G04_LinkBlocked", (3.0, 0.25, 0.18))

    # 高位全景观察机起点：一眼看清暗尘脊、蓝/金入口出口、受阻红线、绿色绕行点与背后 Hubble 猎户座星云！
    eye = ue.Vector(7400.0, 4400.0, 1850.0)
    mid = (entry_pos + exit_pos) * 0.5 + ue.Vector(400.0, 0.0, 0.0)
    rot = ue.MathLibrary.find_look_at_rotation(eye, mid)
    cam = actors.spawn_actor_from_class(ue.CameraActor, eye, rot)
    cam.set_actor_label("G04_DefaultView")
    cam.set_editor_property("tags", ["G04_DefaultView"])
    set_camera_lens(cam, 62.0, 0.35)

    ps = actors.spawn_actor_from_class(ue.PlayerStart, eye, rot)
    ps.set_actor_label("G04_ProbeStart")

    if not levels.save_map(world, "/Game/Voyage/Maps/G04_OrionRelay"):
        raise RuntimeError("G04_OrionRelay 保存失败")
    ue.log("已重建 90FPS P4 关卡：/Game/Voyage/Maps/G04_OrionRelay")


def build_x09_lensing():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    spawn_space_environment(
        actors,
        sky_scale=80000.0,
        sky_rotation=ue.Rotator(pitch=6.0, yaw=40.0, roll=0.0),
        skylight_intensity=0.6,
        skylight_color=(0.70, 0.78, 1.0),
        lower_hemi_color=(0.02, 0.025, 0.04),
        exposure_bias=0.10,
        bloom_intensity=0.35,
    )

    # 1. 导入 4K 官方 NASA/ESA/CSA JWST SMACS 0723 深场高清画幅，与 X09_ArcPairs.json 逐像素精确配准！
    x09_scale = 10.0
    t_webb = import_png_hd(
        DERIVED_M1 / "X09" / "T_X09_WebbDeepField_4K.png",
        "/Game/Voyage/X09/Materials",
        "T_X09_WebbDeepField_4K",
        srgb=True,
        max_size=4096,
    )
    mat_webb = ensure_unlit_texture_material("/Game/Voyage/X09/Materials", "M_X09_WebbDeepField", t_webb, brightness=1.02, two_sided=True)

    plane_meshes = import_glb_hd(DERIVED_M1 / "X09" / "X09_WebbPlane.glb", "X09")
    for m in plane_meshes:
        p = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0.0, 1420.0, 0.0))
        p.set_actor_label("X09_WebbDeepFieldPlane")
        p.set_editor_property("tags", ["X09_DeepField"])
        p.set_actor_scale3d(ue.Vector(x09_scale, x09_scale, x09_scale))
        pc = p.static_mesh_component
        pc.set_static_mesh(m)
        pc.set_material(0, mat_webb)
        pc.set_collision_profile_name("NoCollision")
        pc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        pc.set_cast_shadow(False)
        pc.set_editor_property("bounds_scale", 4.0)

    # 2. 按 X09_ArcPairs.json 实测坐标放置镂空发光瞄准环（绝不遮盖中心真实的橙色引力透镜弯曲星系弧！）
    pair_cfg = json.loads((DERIVED_M0 / "X09" / "X09_ArcPairs.json").read_text(encoding="utf-8"))
    mat_arc_idle = ensure_simple_emissive_material("/Game/Voyage/X09/Materials", "M_X09_ArcIdle", (0.30, 1.95, 3.0))
    ensure_simple_emissive_material("/Game/Voyage/X09/Materials", "M_X09_ArcSelected", (3.5, 2.2, 0.25))
    ensure_simple_emissive_material("/Game/Voyage/X09/Materials", "M_X09_ArcMatched", (0.25, 3.4, 1.45))
    ring_mesh, = import_glb_hd(DERIVED_M1 / "X09" / "X09_ReticleRing.glb", "X09")

    for arc_id, info in pair_cfg["anchors"].items():
        pos = gltf_to_ue(info["gltf_point"], scale_cm=100.0 * x09_scale)
        pos = ue.Vector(pos.x, 1520.0, pos.z)
        marker = actors.spawn_actor_from_class(ue.StaticMeshActor, pos)
        marker.set_actor_label(f"X09_Arc_{arc_id}")
        marker.set_editor_property("tags", ["X09_Arc", f"ArcID_{arc_id}", f"ArcGroup_{info['group']}"])
        marker.set_actor_scale3d(ue.Vector(x09_scale, x09_scale, x09_scale))
        mc = marker.static_mesh_component
        mc.set_static_mesh(ring_mesh)
        mc.set_material(0, mat_arc_idle)
        mc.set_collision_profile_name("NoCollision")
        mc.set_cast_shadow(False)

    # 3. 望远镜固定深场机位（直接放大至中央透镜星系团与橙色爱因斯坦弧区，支持平移 + 双指缩放至 200mm）
    eye = gltf_to_ue(pair_cfg["camera"]["gltf_position"], scale_cm=100.0 * x09_scale)
    target = ue.Vector(-750.0, 1420.0, -180.0)
    rot = ue.MathLibrary.find_look_at_rotation(eye, target)
    cam = actors.spawn_actor_from_class(ue.CameraActor, eye, rot)
    cam.set_actor_label("X09_DefaultView")
    cam.set_editor_property("tags", ["X09_DefaultView"])
    set_camera_lens(cam, 15.5, 0.10)

    ps = actors.spawn_actor_from_class(ue.PlayerStart, eye, rot)
    ps.set_actor_label("X09_TelescopeStart")

    if not levels.save_map(world, "/Game/Voyage/Maps/X09_Lensing"):
        raise RuntimeError("X09_Lensing 保存失败")
    ue.log("已重建 4K JWST P5 关卡：/Game/Voyage/Maps/X09_Lensing")


def main():
    build_s15_titan_radar()
    build_g04_orion_relay()
    build_x09_lensing()


if __name__ == "__main__":
    main()
