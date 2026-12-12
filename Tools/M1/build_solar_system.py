"""构建「完整太阳系 16 天体 Blender 原样英雄高模巡航」关卡 (/Game/Voyage/Maps/SolarSystem_Cruise)。

放开包体限制、100% 忠实搬入源 .blend 英雄网格与原生 4K/5.4K/8K 贴图（零人工外层光圈、零降采样糊化）：
- S01 太阳：18.4K 球体 + 184 条 AIA 171Å 磁弧 + 72 条 AIA 304Å 日珥 + HMI 视向临边暗化 LUT；
- S04 地球：40.3K 英雄地表 + 40.3K 独立 MODIS 云盖 + 原生 5400×2700 地表与海洋镜面遮罩；
- S05 月球：100.3K LOLA 真实地形位移网格 + 4K 贴图与法线；
- S06 火星：156.8K MOLA 真实地形位移网格 + 原生 8192×4096 Viking 8K 贴图 + 5760×2880 MOLA 法线；
- S07 木星：63.3K 网格（含立体大红斑与白卵风暴层）+ 3600×1800 云图；
- S10 土星：32.8K 扁球体 + 10 道独立高分环带（3072×12 径向环带分布贴图，卡西尼缝/恩克缝/基勒缝/F 环全显）；
- S11 天王星（78.2K + 13 道独立环）与 S12 海王星（75.5K + 立体大暗斑 + 14 层甲烷卷云）；
- 全部其余卫星与行星均直采 Blender 英雄高模与 4K 贴图。
"""

import sys
from pathlib import Path
import unreal as ue

_TOOLS = Path(__file__).resolve().parent.parent
for d in (_TOOLS / "M0", _TOOLS / "M1"):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from build_earth_hd import ensure_earth_hd_materials, sun_to_dir_from_rotator
from build_skybox import spawn_space_environment
from layer_ship_maps import install_layer_ship, prototype_light_positions, prototype_parts
from m1_common import (
    DERIVED_HERO36,
    ensure_hd_planet_material,
    ensure_s01_faithful_materials,
    ensure_s10_saturn_ring_3k_material,
    import_glb_hd,
    import_png_hd,
)


# (BodyId, DisplayName, radius_km, glb_stem, tilt_rot, tex_spec=(albedo_png, normal_png, roughness, max_size))
SOLAR_HERO_BODIES = [
    ("S01", "Sun",       56.0, "S01_Sun_Hero",       (0.0,   0.0,  7.2), None),
    ("S02", "Mercury",    8.5, "S02_Mercury_Hero",   (2.0,  18.0,  0.1), ("T_S02_Mercury_Hero.png",   None,                      0.92, 4096)),
    ("S03", "Venus",     14.5, "S03_Venus_Hero",     (3.0, -25.0,  2.6), ("T_S03_Venus_Hero.png",     None,                      0.84, 4096)),
    ("S04", "Earth",     15.0, "S04_Earth_Hero",     (14.0, -28.0, 22.0), None),
    ("S05", "Moon",       7.5, "S05_Moon_Hero",      (4.0,  32.0,  6.7), ("T_S05_Moon_Hero.png",      "T_S05_Moon_Normal.png",   0.94, 4096)),
    ("S06", "Mars",      10.5, "S06_Mars_Hero",      (10.0, -15.0, 25.2), ("T_S06_Mars_Hero.png",      "T_S06_Mars_Normal.png",   0.90, 8192)),
    ("S07", "Jupiter",   44.0, "S07_Jupiter_Hero",   (5.0,  22.0,  3.1), ("T_S07_Jupiter_Hero.png",   None,                      0.80, 4096)),
    ("S08", "Io",         7.5, "S08_Io_Hero",        (2.0, -18.0,  0.4), ("T_S08_Io_Hero.png",        "T_S08_Io_Normal.png",     0.88, 4096)),
    ("S09", "Europa",     7.5, "S09_Europa_Hero",    (4.0,  12.0,  0.5), ("T_S09_Europa_Hero.png",    "T_S09_Europa_Normal.png", 0.72, 4096)),
    ("S10", "Saturn",    36.0, "S10_Saturn_Hero",    (14.0, -22.0, 26.7), ("T_S10_Saturn_Albedo.png",  None,                      0.82, 4096)),
    ("S11", "Uranus",    22.0, "S11_Uranus_Hero",    (8.0,  15.0, 82.0), ("T_S11_Uranus_Hero.png",    None,                      0.78, 4096)),
    ("S12", "Neptune",   22.0, "S12_Neptune_Hero",   (10.0, -20.0, 28.3), ("T_S12_Neptune_Hero.png",   None,                      0.78, 4096)),
    ("S13", "Triton",     6.8, "S13_Triton_Hero",    (6.0,  28.0, 15.0), ("T_S13_TritonClean.png",    None,                      0.84, 4096)),
    ("S14", "Enceladus",  6.5, "S14_Enceladus_Hero", (4.0, -10.0,  0.5), ("T_S14_Enceladus_Hero.png", None,                      0.66, 4096)),
    ("S15", "Titan",      9.5, "S15_Titan_Hero",     (8.0,  16.0, 26.7), ("T_S15_Titan_Hero.png",     None,                      0.86, 4096)),
    ("S16", "Pluto",      6.5, "S16_Pluto_Hero",     (6.0,  25.0, 14.0), ("T_S16_Pluto_Hero.png",     None,                      0.88, 4096)),
]


def _apply_solar_part_material(comp, body_id, m_idx, m_name, mats, hd_mat):
    if body_id == "S01":
        if "Loops304" in m_name:
            comp.set_material(0, mats["s01_loops304"])
        elif "Loops" in m_name:
            comp.set_material(0, mats["s01_loops171"])
        else:
            comp.set_material(0, mats["s01_171"])
    elif body_id == "S04":
        comp.set_material(0, mats["earth_clouds"] if "Clouds" in m_name else mats["earth_surf"])
    elif body_id == "S10":
        comp.set_material(0, mats["saturn_ring"] if "Ring" in m_name else hd_mat)
    elif hd_mat is not None and m_idx == 0:
        comp.set_material(0, hd_mat)


def main():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    # 1. 可随动深空银河天穹（运行时随无限缩放自动动态扩张，永不裁边）
    sky, _, _ = spawn_space_environment(
        actors,
        sky_scale=2400000.0,
        sky_rotation=ue.Rotator(pitch=14.0, yaw=132.0, roll=22.0),
        skylight_intensity=1.9,
        skylight_color=(0.76, 0.86, 1.0),
        lower_hemi_color=(0.04, 0.06, 0.11),
        exposure_bias=0.40,
        bloom_intensity=0.38,
    )
    sky.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)

    sun_pitch, sun_yaw = -24.0, 38.0
    sun_light = actors.spawn_actor_from_class(
        ue.DirectionalLight, ue.Vector(0, 0, 80000), ue.Rotator(pitch=sun_pitch, yaw=sun_yaw, roll=0)
    )
    sun_light.set_actor_label("SolarSystemSunLight")
    sun_light.set_editor_property("tags", ["SolarSunLight"])
    sc = sun_light.get_component_by_class(ue.DirectionalLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("forward_shading_priority", 1)
    sc.set_intensity(4.8)
    sc.set_light_color(ue.LinearColor(1.0, 0.96, 0.90, 1.0))

    # 2. 构建太阳 3 波段（含 HMI 临边 LUT + 184/72 条三维磁弧日珥）、地球 5.4K、土星 3K 十环共享材质
    sun_dir_vec = sun_to_dir_from_rotator(sun_pitch, sun_yaw)
    m_171, m_hmi, m_304, m_loops171, m_loops304 = ensure_s01_faithful_materials()
    m_earth_surf, m_earth_clouds, _ = ensure_earth_hd_materials(sun_to_dir=sun_dir_vec)
    m_saturn_ring = ensure_s10_saturn_ring_3k_material("/Game/Voyage/Solar/Materials")
    mats = {
        "s01_171": m_171,
        "s01_hmi": m_hmi,
        "s01_304": m_304,
        "s01_loops171": m_loops171,
        "s01_loops304": m_loops304,
        "earth_surf": m_earth_surf,
        "earth_clouds": m_earth_clouds,
        "saturn_ring": m_saturn_ring,
    }

    # 3. 沿黄道线间隔 1,200 km 逐一布置全部 16 颗太阳系英雄高模天体（单星观测时由 C++ 隐藏其余天体实现真正无限拉远不串台）
    SECTOR_SPACING_CM = 120000000.0  # 1,200 km
    mat_folder = "/Game/Voyage/Solar/Materials"
    cached_meshes = {}
    cached_hd_mats = {}

    for idx, (body_id, name, radius_km, glb_stem, tilt, tex_spec) in enumerate(SOLAR_HERO_BODIES):
        center = ue.Vector(idx * SECTOR_SPACING_CM, 0.0, 0.0)
        rot = ue.Rotator(pitch=tilt[0], yaw=tilt[1], roll=tilt[2])

        anchor = actors.spawn_actor_from_class(ue.TargetPoint, center)
        anchor.set_actor_label(f"SolarAnchor_{body_id}")
        anchor.set_editor_property("tags", ["SolarAnchor", f"SolarAnchor_{body_id}", f"RadiusKm_{radius_km:.1f}"])

        meshes = import_glb_hd(DERIVED_HERO36 / f"{glb_stem}.glb", "Solar")
        cached_meshes[body_id] = meshes

        hd_mat = None
        if tex_spec is not None:
            alb_file, nrm_file, rough, max_sz = tex_spec
            alb_tex = import_png_hd(DERIVED_HERO36 / alb_file, mat_folder, Path(alb_file).stem, srgb=True, max_size=max_sz)
            nrm_tex = None
            if nrm_file:
                nrm_tex = import_png_hd(
                    DERIVED_HERO36 / nrm_file, mat_folder, Path(nrm_file).stem, srgb=False, max_size=max_sz, is_normal=True
                )
            hd_mat = ensure_hd_planet_material(mat_folder, f"M_{body_id}_{name}_Hero", alb_tex, nrm_tex, roughness=rough)
            cached_hd_mats[body_id] = hd_mat

        # 所有 Hero36 太阳系模型原生半径均为 10.0m (1000cm) -> scale = radius_km * 100.0
        scale_val = radius_km * 100.0
        for m_idx, mesh_asset in enumerate(meshes):
            m_name = mesh_asset.get_name()
            # S12 海王星 4K 主球面已含高对比甲烷卷云与大暗斑，跳过悬空外贴的不透明卷云碎片防边缘凸片穿帮
            if body_id == "S12" and m_idx > 0:
                continue
            a = actors.spawn_actor_from_class(ue.StaticMeshActor, center, rot)
            a.set_actor_label(f"{body_id}_{name}_{m_idx:02d}")
            tags = ["SolarBody", f"SolarBody_{body_id}"]
            if body_id == "S01":
                if "Loops304" in m_name:
                    tags.append("S01_SunLoops304")
                elif "Loops" in m_name:
                    tags.append("S01_SunLoops171")
                    tags.append("S01_SunLoops")
                else:
                    tags.append("S01_SunGlobe")
            elif body_id == "S04" and "Clouds" in m_name:
                tags.append("SolarEarthClouds")
            a.set_editor_property("tags", tags)
            a.set_actor_scale3d(ue.Vector(scale_val, scale_val, scale_val))
            comp = a.static_mesh_component
            if body_id == "S04" and "Clouds" in m_name:
                comp.set_mobility(ue.ComponentMobility.MOVABLE)
            comp.set_static_mesh(mesh_asset)
            _apply_solar_part_material(comp, body_id, m_idx, m_name, mats, hd_mat)
            if body_id == "S01" and "Loops304" in m_name:
                a.set_actor_hidden_in_game(True)
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            comp.set_cast_shadow(False)
            comp.set_editor_property("bounds_scale", 8.0)

    # 4. 太阳系全景星台（Grand Orrery，复用全部英雄网格与材质，零额外贴图开销）
    ORRERY_ORIGIN = ue.Vector(-120000000.0, 0.0, 0.0)
    orrery_anchor = actors.spawn_actor_from_class(ue.TargetPoint, ORRERY_ORIGIN)
    orrery_anchor.set_actor_label("SolarAnchor_Overview")
    orrery_anchor.set_editor_property("tags", ["SolarAnchor", "SolarAnchor_Overview", "RadiusKm_45"])

    ORRERY_LAYOUT = [
        ("S01", "Sun",     (+25.8,  +4.5, +0.4),  5.4, (0.0,   0.0,   7.2)),
        ("S02", "Mercury", (+18.2,  -1.2, -0.3),  0.95,(4.0,  22.0,   0.1)),
        ("S03", "Venus",   (+15.0,  -1.8, +0.4),  1.45,(5.0, -25.0,   2.6)),
        ("S04", "Earth",   (+11.0,  -2.0, -0.2),  1.75,(14.0, -32.0, 22.0)),
        ("S06", "Mars",    ( +7.2,  -1.6, +0.5),  1.25,(10.0, -18.0, 25.2)),
        ("S07", "Jupiter", ( +1.4,  -0.4, +0.2),  3.45,(5.0,  20.0,   3.1)),
        ("S10", "Saturn",  ( -8.8,  +1.0, -0.1),  2.35,(22.0, -18.0, 24.0)),
        ("S11", "Uranus",  (-17.2,  +2.0, +0.5),  1.80,(14.0,  18.0, 82.0)),
        ("S12", "Neptune", (-22.4,  +2.5, -0.3),  1.80,(10.0, -22.0, 28.3)),
    ]
    for body_id, name, (ox, oy, oz), r_km, tilt in ORRERY_LAYOUT:
        pos = ORRERY_ORIGIN + ue.Vector(ox * 100000.0, oy * 100000.0, oz * 100000.0)
        rot = ue.Rotator(pitch=tilt[0], yaw=tilt[1], roll=tilt[2])
        meshes = cached_meshes.get(body_id, [])
        hd_mat = cached_hd_mats.get(body_id)
        scale_val = r_km * 100.0
        for m_idx, mesh_asset in enumerate(meshes):
            m_name = mesh_asset.get_name()
            if body_id == "S01" and "Loops304" in m_name:
                continue
            if body_id == "S12" and m_idx > 0:
                continue
            a = actors.spawn_actor_from_class(ue.StaticMeshActor, pos, rot)
            a.set_actor_label(f"Orrery_{body_id}_{name}_{m_idx:02d}")
            a.set_editor_property("tags", ["SolarOrrery", f"Orrery_{body_id}"])
            a.set_actor_scale3d(ue.Vector(scale_val, scale_val, scale_val))
            comp = a.static_mesh_component
            comp.set_static_mesh(mesh_asset)
            _apply_solar_part_material(comp, body_id, m_idx, m_name, mats, hd_mat)
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            comp.set_cast_shadow(False)
            comp.set_editor_property("bounds_scale", 8.0)

    # 5. 可驾驶 585m 月舰 V7
    for part in prototype_parts():
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
        actor.set_actor_label(part.get_name())
        actor.set_editor_property("tags", ["E04_Moonship", part.get_name()])
        actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.static_mesh_component.set_static_mesh(part)
        actor.static_mesh_component.set_collision_profile_name("NoCollision")

    for idx, loc in enumerate(prototype_light_positions()):
        glow = actors.spawn_actor_from_class(ue.PointLight, ue.Vector(*loc))
        glow.set_actor_label(f"SolarShipBayLight_{idx}")
        glow.set_editor_property("tags", ["V7_HabitatLight"])
        pc = glow.get_component_by_class(ue.PointLightComponent)
        pc.set_mobility(ue.ComponentMobility.MOVABLE)
        pc.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
        pc.set_intensity(18.0)
        pc.set_attenuation_radius(19000.0)
        pc.set_light_color(ue.LinearColor(1.0, 0.72, 0.34, 1.0))
        pc.set_cast_shadows(False)

    ps = actors.spawn_actor_from_class(ue.PlayerStart, ue.Vector(0, -160000, 60000), ue.Rotator(pitch=-18, yaw=90, roll=0))
    ps.set_actor_label("SolarSystemStart")

    map_path = "/Game/Voyage/Maps/SolarSystem_Cruise"
    install_layer_ship(world, "SolarSystem_Cruise")
    if not levels.save_map(world, map_path):
        raise RuntimeError("太阳系地图保存失败")
    ue.log(f"太阳系全 16 英雄高模地图已保存：{map_path}（{len(actors.get_all_level_actors())} 个演员）")


if __name__ == "__main__":
    main()
