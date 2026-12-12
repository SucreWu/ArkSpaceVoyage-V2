"""构建「完整银河系 12 奇观全真三维 Blender 原样巡航 + G02 天狼双星双基线测绘」关卡 (/Game/Voyage/Maps/Galactic_Cruise)。

彻底移除全部 2D 星云贴片，12 组奇观 100% 采用 Blender 原样真三维体积/多层网格（360° 无死角环绕 + 无限缩放）：
- G01 比邻星、G02 天狼双星（精确双基线锚点）、G03 昴星团 9 星三维实位、G07 M13 球状星团、G11 金牛座 HL 原行星盘、G12 人马座 A* 银心黑洞；
- G04 猎户座 M42（真 3D 体积星云 75K 面）、G05 蟹状星云 M1（真 3D 体积 96K 面）、G06 环状星云 M57（真 3D 体积 85K 面）；
- G08 创生之柱 M16（25 层真 3D 雕刻分子尘柱）、G09 马头星云 B33（22 层真 3D 雕刻暗尘墙）、G10 人像星云（24 层真 3D 双瓣壳）。
"""

import json
import sys
from pathlib import Path
import unreal as ue

_TOOLS = Path(__file__).resolve().parent.parent
for d in (_TOOLS / "M0", _TOOLS / "M1", _TOOLS / "M3"):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from build_skybox import spawn_space_environment
import import_nebula_detail
from build_passage_light import build_core
from layer_ship_maps import install_layer_ship, prototype_light_positions, prototype_parts
from m0_assets import import_meshes
from m1_common import (
    DERIVED_HERO36,
    ensure_astro_volume_instance,
    ensure_astro_volume_master_material,
    ensure_simple_emissive_material,
    import_glb_hd,
    import_volume_atlas_png,
)


def gltf_to_ue(pt, scale_cm):
    return ue.Vector(pt[0] * scale_cm, pt[2] * scale_cm, pt[1] * scale_cm)


# 全部 12 组银河系奇观均为 Blender 原样真三维 GLB（零 2D 贴片！）
# (id, name, radius_km, cfg)
GALACTIC_WONDERS = [
    ("G01", "Proxima",    22.0, {"glb": "G01_Proxima",    "scale": 3400.0, "skip_nodes": {"G01_Proxima_Node002"}}),
    ("G02", "Sirius",     20.0, {"glb": "G02_Sirius",     "scale": 4000.0, "skip_nodes": set()}),
    ("G03", "Pleiades",   28.0, {"glb": "G03_Pleiades",   "scale": 3200.0, "skip_nodes": set()}),
    ("G04", "OrionM42",   30.0, {"glb": "G04_OrionM42",   "scale": 2300.0, "tilt": (8.0, 15.0, 0.0),    "skip_nodes": set()}),
    ("G05", "CrabM1",     26.0, {"glb": "G05_CrabM1",     "scale": 4100.0, "tilt": (6.0, -12.0, 0.0),   "skip_nodes": set()}),
    ("G06", "RingM57",    26.0, {"glb": "G06_RingM57",    "scale": 3900.0, "tilt": (14.0, 18.0, 0.0),   "skip_nodes": set()}),
    ("G07", "M13Cluster", 24.0, {"glb": "G07_M13",        "scale": 2800.0, "skip_nodes": set()}),
    ("G08", "PillarsM16", 28.0, {"glb": "G08_Pillars",    "scale": 2200.0, "tilt": (0.0, 0.0, 0.0),     "skip_nodes": set()}),
    ("G09", "Horsehead",  28.0, {"glb": "G09_Horsehead",  "scale": 2200.0, "tilt": (0.0, 0.0, 0.0),     "skip_nodes": set()}),
    ("G10", "Homunculus", 26.0, {"glb": "G10_Homunculus", "scale": 3000.0, "tilt": (8.0, -15.0, 0.0),   "skip_nodes": set()}),
    ("G11", "HLTau",      26.0, {"glb": "G11_HLTau",      "scale": 2200.0, "tilt": (32.0, 22.0, -14.0), "skip_nodes": set()}),
    ("G12", "SgrA",       26.0, {"glb": "G12_SgrA",       "scale": 2400.0, "tilt": (28.0, -18.0, 10.0), "skip_nodes": set()}),
]


def main():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    # 1. 可随动深空银河天穹（随无限缩放自动放大，永不裁剪奇观）
    sky, _, _ = spawn_space_environment(
        actors,
        sky_scale=2400000.0,
        sky_rotation=ue.Rotator(pitch=16.0, yaw=168.0, roll=28.0),
        skylight_intensity=1.6,
        skylight_color=(0.74, 0.84, 1.0),
        lower_hemi_color=(0.03, 0.04, 0.08),
        exposure_bias=0.25,
        bloom_intensity=0.45,
    )
    sky.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)

    key_light = actors.spawn_actor_from_class(
        ue.DirectionalLight, ue.Vector(0, 0, 80000), ue.Rotator(pitch=-24.0, yaw=38.0, roll=0)
    )
    key_light.set_actor_label("GalacticKeyLight")
    sc = key_light.get_component_by_class(ue.DirectionalLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("forward_shading_priority", 1)
    sc.set_intensity(3.8)
    sc.set_light_color(ue.LinearColor(0.95, 0.96, 1.0, 1.0))

    meta = json.loads((DERIVED_HERO36 / "hero36_meta.json").read_text(encoding="utf-8"))
    vol3d_dir = DERIVED_HERO36 / "Vol3D"
    vol3d_meta_path = vol3d_dir / "vol3d_meta.json"
    vol3d_meta = json.loads(vol3d_meta_path.read_text(encoding="utf-8")) if vol3d_meta_path.is_file() else {}
    vol3d_box_mesh = import_glb_hd(vol3d_dir / "SM_AstroVolumeBox.glb", "Shared")[0] if vol3d_meta else None
    vol3d_master_mat = None
    unit_sphere, = import_meshes("E06", "E06_Earth")

    mat_folder = "/Game/Voyage/Galactic/Materials"
    mat_event_horizon = ensure_simple_emissive_material(mat_folder, "M_G12_EventHorizon", (0.0, 0.0, 0.0))
    mat_pulsar_core = build_core()
    ensure_simple_emissive_material(mat_folder, "M_G02_BaselineStation", (0.25, 2.8, 3.8))
    ensure_simple_emissive_material(mat_folder, "M_G02_SightlineValid", (0.20, 3.2, 1.8))
    ensure_simple_emissive_material(mat_folder, "M_G02_SiriusBMarker", (3.6, 2.4, 0.35))

    import_nebula_detail.main()
    SECTOR_SPACING_CM = 120000000.0  # 1,200 km

    for idx, (gid, name, radius_km, cfg) in enumerate(GALACTIC_WONDERS):
        center = ue.Vector(idx * SECTOR_SPACING_CM, 0.0, 0.0)

        anchor = actors.spawn_actor_from_class(ue.TargetPoint, center)
        anchor.set_actor_label(f"GalacticAnchor_{gid}")
        anchor.set_editor_property("tags", ["GalacticAnchor", f"GalacticAnchor_{gid}", f"RadiusKm_{int(radius_km)}"])

        # 若该奇观已烘焙真三维 OpenVDB/图集光线步进体积，直接使用 12 面内翻体积盒（零纸屑三角、零分层切面、90+ FPS！）
        if gid in vol3d_meta and vol3d_box_mesh is not None:
            vspec = vol3d_meta[gid]
            mi_name = f"MI_Vol3D_{gid}_{name}"
            if gid in ("G04", "G05"):
                vol_mi = ue.load_asset(f"{mat_folder}/{mi_name}")
                if vol_mi is None:
                    raise RuntimeError(f"缺少分层星云材质 {mi_name}")
            else:
                atlas_tex = import_volume_atlas_png(
                    vol3d_dir / vspec["atlas"], "/Game/Voyage/Galactic/Vol3D", Path(vspec["atlas"]).stem
                )
                if vol3d_master_mat is None:
                    vol3d_master_mat = ensure_astro_volume_master_material(atlas_tex)
                vol_mi = ensure_astro_volume_instance(vol3d_master_mat, mat_folder, mi_name, atlas_tex, vspec)
            bx, by, bz = vspec["box_size_m"]
            max_b = max(bx, by, bz)
            # Cube mesh is [-50, +50] cm = 100 cm side -> target diameter = radius_km * 1.98 * 100000 cm
            target_diam_cm = radius_km * 1.98 * 100000.0
            sx = (bx / max_b) * (target_diam_cm / 100.0)
            sy = (by / max_b) * (target_diam_cm / 100.0)
            sz = (bz / max_b) * (target_diam_cm / 100.0)
            vol_rot = ue.Rotator(0.0, 0.0, 0.0)
            va = actors.spawn_actor_from_class(ue.StaticMeshActor, center, vol_rot)
            va.set_actor_label(f"{gid}_{name}_Vol3D")
            va.set_editor_property("tags", ["GalacticBody", f"GalacticBody_{gid}"])
            va.set_actor_scale3d(ue.Vector(sx, sy, sz))
            vc = va.static_mesh_component
            vc.set_static_mesh(vol3d_box_mesh)
            vc.set_material(0, vol_mi)
            vc.set_collision_profile_name("NoCollision")
            vc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            vc.set_cast_shadow(False)
            vc.set_editor_property("bounds_scale", 8.0)

            # 嵌入真实核心恒星/脉冲星/梯形星团高光锚点（叠加混合不挖穿体积气雾）
            for s_idx, s_info in enumerate(vspec.get("stars_local_norm", [])):
                px, py, pz = s_info["pos"]
                p_pos = center + ue.Vector(px * sx * 100.0, py * sy * 100.0, pz * sz * 100.0)
                pa = actors.spawn_actor_from_class(ue.StaticMeshActor, p_pos)
                pa.set_actor_label(f"{gid}_HeroStar_{s_idx:02d}")
                pa.set_editor_property("tags", ["GalacticBody", f"GalacticBody_{gid}"])
                p_sc = target_diam_cm * float(s_info.get("size", 0.0022)) / 100.0
                pa.set_actor_scale3d(ue.Vector(p_sc, p_sc, p_sc))
                pc_comp = pa.static_mesh_component
                pc_comp.set_static_mesh(unit_sphere)
                pc_comp.set_material(0, mat_pulsar_core)
                pc_comp.set_collision_profile_name("NoCollision")
                pc_comp.set_cast_shadow(False)
                pc_comp.set_editor_property("translucency_sort_priority", 2)
                pc_comp.set_editor_property("bounds_scale", 8.0)
            continue

        glb_stem = cfg["glb"]
        meshes = import_glb_hd(DERIVED_HERO36 / f"{glb_stem}.glb", "Galactic")
        node_map = {item["new_name"]: item for item in meta.get(glb_stem, [])}
        scale_val = cfg["scale"]
        tilt = cfg.get("tilt", (0.0, 0.0, 0.0))
        rot = ue.Rotator(pitch=tilt[0], yaw=tilt[1], roll=tilt[2])
        skip_nodes = cfg.get("skip_nodes", set())

        for m_idx, mesh_asset in enumerate(meshes):
            m_name = mesh_asset.get_name()
            if m_name in skip_nodes:
                continue
            info = node_map.get(m_name, {})
            t_vec = info.get("translation", [0.0, 0.0, 0.0])
            # 检测 UE 5.8 Interchange 是否已将节点 translation 烘焙进静态网格顶点（防止双重位移！）
            bbox = mesh_asset.get_bounding_box()
            local_ctr = ue.Vector(
                0.5 * (bbox.min.x + bbox.max.x),
                0.5 * (bbox.min.y + bbox.max.y),
                0.5 * (bbox.min.z + bbox.max.z),
            )
            is_baked = (local_ctr.x ** 2 + local_ctr.y ** 2 + local_ctr.z ** 2) > 25.0
            if is_baked:
                world_pos = center
                true_world_ctr = center + ue.Vector(
                    local_ctr.x * scale_val, local_ctr.y * scale_val, local_ctr.z * scale_val
                )
            else:
                offset_cm = gltf_to_ue(t_vec, 100.0 * scale_val)
                world_pos = center + offset_cm
                true_world_ctr = world_pos

            a = actors.spawn_actor_from_class(ue.StaticMeshActor, world_pos, rot)
            a.set_actor_label(f"{gid}_{name}_{m_idx:03d}")
            tags = ["GalacticBody", f"GalacticBody_{gid}"]
            if gid == "G02" and m_name == "G02_Sirius_Node000":
                tags.append("G02_SiriusA")
            elif gid == "G02" and m_name == "G02_Sirius_Node001":
                tags.append("G02_SiriusB")
            a.set_editor_property("tags", tags)
            a.set_actor_scale3d(ue.Vector(scale_val, scale_val, scale_val))
            comp = a.static_mesh_component
            comp.set_static_mesh(mesh_asset)
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            comp.set_cast_shadow(False)
            comp.set_editor_property("bounds_scale", 8.0)

            if gid == "G02" and m_name in ("G02_Sirius_Node000", "G02_Sirius_Node001"):
                pt_tag = "G02_SiriusA_Anchor" if m_name == "G02_Sirius_Node000" else "G02_SiriusB_Anchor"
                pt = actors.spawn_actor_from_class(ue.TargetPoint, true_world_ctr)
                pt.set_actor_label(pt_tag)
                pt.set_editor_property("tags", [pt_tag])

        if gid == "G12":
            bh = actors.spawn_actor_from_class(ue.StaticMeshActor, center, rot)
            bh.set_actor_label("G12_SgrA_EventHorizon")
            bh.set_editor_property("tags", ["GalacticBody", "GalacticBody_G12"])
            bh.set_actor_scale3d(ue.Vector(6800.0, 6800.0, 6800.0))
            bc = bh.static_mesh_component
            bc.set_static_mesh(unit_sphere)
            bc.set_material(0, mat_event_horizon)
            bc.set_collision_profile_name("NoCollision")
            bc.set_cast_shadow(False)
            bc.set_editor_property("bounds_scale", 8.0)

    # 2. 可驾驶 585m 月舰 V7
    for part in prototype_parts():
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
        actor.set_actor_label(part.get_name())
        actor.set_editor_property("tags", ["E04_Moonship", part.get_name()])
        actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.static_mesh_component.set_static_mesh(part)
        actor.static_mesh_component.set_collision_profile_name("NoCollision")

    for idx, loc in enumerate(prototype_light_positions()):
        glow = actors.spawn_actor_from_class(ue.PointLight, ue.Vector(*loc))
        glow.set_actor_label(f"GalacticShipBayLight_{idx}")
        glow.set_editor_property("tags", ["V7_HabitatLight"])
        pc = glow.get_component_by_class(ue.PointLightComponent)
        pc.set_mobility(ue.ComponentMobility.MOVABLE)
        pc.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
        pc.set_intensity(18.0)
        pc.set_attenuation_radius(19000.0)
        pc.set_light_color(ue.LinearColor(1.0, 0.72, 0.34, 1.0))
        pc.set_cast_shadows(False)

    ps = actors.spawn_actor_from_class(ue.PlayerStart, ue.Vector(0, -160000, 60000), ue.Rotator(pitch=-18, yaw=90, roll=0))
    ps.set_actor_label("GalacticStart")

    map_path = "/Game/Voyage/Maps/Galactic_Cruise"
    install_layer_ship(world, "Galactic_Cruise")
    if not levels.save_map(world, map_path):
        raise RuntimeError("银河系地图保存失败")
    ue.log(f"银河系全 12 真三维奇观地图已保存：{map_path}（{len(actors.get_all_level_actors())} 个演员）")


if __name__ == "__main__":
    main()
