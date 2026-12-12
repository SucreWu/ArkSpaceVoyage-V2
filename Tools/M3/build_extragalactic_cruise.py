"""构建第五幕「河外星系 8 大星系全真三维巡航」关卡 (/Game/Voyage/Maps/Extragalactic_Cruise)。

接入全部 8 座 Blender 原样真三维河外星系（360° 环绕 + 无限缩放）：
- X01 仙女座星系 M31（60K 面多层旋臂与尘带）
- X02 涡状星系 M51 与伴星系 NGC 5195（7 层真三维旋臂与潮汐桥）
- X03 针状星系 NGC 4565（50.4 万面侧向银盘与暗尘带）
- X04 雪茄星系 M82（125 层三维星暴双极超风）
- X05 大麦哲伦云与蜘蛛星云（102 层不规则矮星系三维恒星云）
- X06 触须星系 NGC 4038/4039（102 层双星系碰撞潮汐尾）
- X07 半人马座 A（201 层活跃星系核尘带与双极射电喷流）
- X09 SMACS 0723 引力透镜星系团（JWST 深场三维景深分层）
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
from build_irregular import bind_region
from layer_ship_maps import install_layer_ship, prototype_light_positions, prototype_parts
from m1_common import (
    DERIVED_HERO36,
    REGISTRY,
    _connect,
    _connect_prop,
    _get_or_create_mat,
    ensure_astro_volume_instance,
    ensure_astro_volume_master_material,
    import_glb_hd,
    import_volume_atlas_png,
)


def gltf_to_ue(pt, scale_cm):
    return ue.Vector(pt[0] * scale_cm, pt[2] * scale_cm, pt[1] * scale_cm)


def ensure_x01_additive_materials():
    """为 X01 仙女座 M31 构建黑底零遮挡加法自发光银盘材质与柔和暖金核球材质（忠实复刻 Blender Emission+Transparent）。"""
    mat_folder = "/Game/Voyage/Extragalactic/Materials"
    lib = ue.MaterialEditingLibrary
    ar = ue.AssetRegistryHelpers.get_asset_registry()
    ar.scan_paths_synchronous(["/Game/Voyage/Extragalactic/X01_Andromeda/Textures"], True)
    tex_by_name = {}
    for e in ar.get_assets_by_path("/Game/Voyage/Extragalactic/X01_Andromeda/Textures", recursive=True):
        if str(e.asset_class_path.asset_name) == "Texture2D":
            t = e.get_asset()
            if isinstance(t, ue.Texture2D):
                tex_by_name[t.get_name()] = t

    disk_mats = []
    for idx, tname in enumerate(("T_X01_Andromeda_10", "T_X01_Andromeda_11", "T_X01_Andromeda_12")):
        tex = tex_by_name.get(tname)
        if tex is None and tex_by_name:
            tex = list(tex_by_name.values())[min(idx, len(tex_by_name) - 1)]
        mat, _ = _get_or_create_mat(mat_folder, f"M_X01_DiskAdd_{idx:02d}")
        lib.delete_all_material_expressions(mat)
        mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
        mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
        mat.set_editor_property("two_sided", True)
        if tex is not None:
            samp = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -480, -40)
            samp.set_editor_property("texture", tex)
            samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
            gain = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -480, 140)
            gain.set_editor_property("r", 1.15)
            mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -200, 20)
            _connect(lib, samp, "", mul, "A")
            _connect(lib, gain, "", mul, "B")
            _connect_prop(lib, mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
        lib.recompile_material(mat)
        REGISTRY.save_loaded_asset(mat, False)
        disk_mats.append(mat)

    # 仙女座中央暖金核球柔光（N·V 中心亮、边缘自然淡出至 0，无硬球边界）
    core_mat, _ = _get_or_create_mat(mat_folder, "M_X01_CoreGlow")
    lib.delete_all_material_expressions(core_mat)
    core_mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    core_mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    core_mat.set_editor_property("two_sided", False)
    vn = lib.create_material_expression(core_mat, ue.MaterialExpressionVertexNormalWS, -780, -80)
    cam = lib.create_material_expression(core_mat, ue.MaterialExpressionCameraVectorWS, -780, 60)
    ndv = lib.create_material_expression(core_mat, ue.MaterialExpressionDotProduct, -580, 0)
    _connect(lib, vn, "", ndv, "A")
    _connect(lib, cam, "", ndv, "B")
    cl = lib.create_material_expression(core_mat, ue.MaterialExpressionClamp, -420, 0)
    cl.set_editor_property("min_default", 0.0)
    cl.set_editor_property("max_default", 1.0)
    _connect(lib, ndv, "", cl, "")
    pw_e = lib.create_material_expression(core_mat, ue.MaterialExpressionConstant, -420, 120)
    pw_e.set_editor_property("r", 2.8)
    pw = lib.create_material_expression(core_mat, ue.MaterialExpressionPower, -240, 20)
    _connect(lib, cl, "", pw, "Base")
    _connect(lib, pw_e, "", pw, "Exp")
    col = lib.create_material_expression(core_mat, ue.MaterialExpressionConstant3Vector, -240, 160)
    col.set_editor_property("constant", ue.LinearColor(0.28, 0.22, 0.14, 1.0))
    mul_c = lib.create_material_expression(core_mat, ue.MaterialExpressionMultiply, -40, 60)
    _connect(lib, pw, "", mul_c, "A")
    _connect(lib, col, "", mul_c, "B")
    _connect_prop(lib, mul_c, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(core_mat)
    REGISTRY.save_loaded_asset(core_mat, False)
    return disk_mats, core_mat


# (xid, name, radius_km, cfg)
EXTRAGALACTIC_BODIES = [
    ("X01", "Andromeda",  34.0, {"glb": "X01_Andromeda",  "scale": 2600.0, "tilt": (24.0, -18.0, 12.0)}),
    ("X02", "Whirlpool",  32.0, {"glb": "X02_Whirlpool",  "scale": 2600.0, "tilt": (16.0, 12.0, 0.0)}),
    ("X03", "Needle",     36.0, {"glb": "X03_Needle",     "scale": 2150.0, "tilt": (10.0, -14.0, 8.0)}),
    ("X04", "CigarM82",   32.0, {"glb": "X04_CigarM82",   "scale": 2300.0, "tilt": (12.0, 16.0, -10.0)}),
    ("X05", "LMC",        28.0, {"glb": "X05_LMC",        "scale": 3400.0, "tilt": (0.0, 0.0, 0.0)}),
    ("X06", "Antennae",   30.0, {"glb": "X06_Antennae",   "scale": 3400.0, "tilt": (0.0, 0.0, 0.0)}),
    ("X07", "CentaurusA", 30.0, {"glb": "X07_CentaurusA", "scale": 3400.0, "tilt": (0.0, 0.0, 0.0)}),
    ("X09", "SMACS0723",  30.0, {"glb": "X09_SMACS0723",  "scale": 3400.0, "tilt": (0.0, 0.0, 0.0)}),
]


def main():
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    levels = ue.EditorLoadingAndSavingUtils
    world = levels.new_blank_map(False)

    # 保证 Extragalactic/Materials 目录存在以匹配 DefaultGame.ini AlwaysCook
    REGISTRY.make_directory("/Game/Voyage/Extragalactic/Materials")

    # 1. 可随动深空星海天穹
    sky, _, _ = spawn_space_environment(
        actors,
        sky_scale=2400000.0,
        sky_rotation=ue.Rotator(pitch=22.0, yaw=215.0, roll=18.0),
        skylight_intensity=1.5,
        skylight_color=(0.74, 0.84, 1.0),
        lower_hemi_color=(0.02, 0.03, 0.06),
        exposure_bias=0.20,
        bloom_intensity=0.45,
    )
    sky.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)

    key_light = actors.spawn_actor_from_class(
        ue.DirectionalLight, ue.Vector(0, 0, 80000), ue.Rotator(pitch=-22.0, yaw=42.0, roll=0)
    )
    key_light.set_actor_label("ExtragalacticKeyLight")
    sc = key_light.get_component_by_class(ue.DirectionalLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("forward_shading_priority", 1)
    sc.set_intensity(3.6)
    sc.set_light_color(ue.LinearColor(0.95, 0.96, 1.0, 1.0))

    meta = json.loads((DERIVED_HERO36 / "hero36_meta.json").read_text(encoding="utf-8"))
    vol3d_dir = DERIVED_HERO36 / "Vol3D"
    vol3d_meta_path = vol3d_dir / "vol3d_meta.json"
    vol3d_meta = json.loads(vol3d_meta_path.read_text(encoding="utf-8")) if vol3d_meta_path.is_file() else {}
    vol3d_box_mesh = import_glb_hd(vol3d_dir / "SM_AstroVolumeBox.glb", "Shared")[0] if vol3d_meta else None
    vol3d_master_mat = None
    mat_folder = "/Game/Voyage/Extragalactic/Materials"
    SECTOR_SPACING_CM = 120000000.0  # 1,200 km

    for idx, (xid, name, radius_km, cfg) in enumerate(EXTRAGALACTIC_BODIES):
        center = ue.Vector(idx * SECTOR_SPACING_CM, 0.0, 0.0)

        anchor = actors.spawn_actor_from_class(ue.TargetPoint, center)
        anchor.set_actor_label(f"ExtragalacticAnchor_{xid}")
        anchor.set_editor_property(
            "tags", ["ExtragalacticAnchor", f"ExtragalacticAnchor_{xid}", f"RadiusKm_{int(radius_km)}"]
        )

        # 若该河外星系已烘焙 OpenVDB 真三维体积光线步进图集（X01/X03/X04/X05/X06/X07），直接使用 12 面体积盒（零切片网格线、暗尘带锐利、90+ FPS！）
        if xid in vol3d_meta and vol3d_box_mesh is not None:
            vspec = vol3d_meta[xid]
            atlas_tex = import_volume_atlas_png(
                vol3d_dir / vspec["atlas"], "/Game/Voyage/Extragalactic/Vol3D", Path(vspec["atlas"]).stem
            )
            if xid in ("X05", "X06"):
                vol_mi = bind_region(xid, atlas_tex, vspec)
            else:
                if xid == "X01":
                    parent = ensure_astro_volume_master_material(atlas_tex, spiral=True)
                else:
                    if vol3d_master_mat is None:
                        vol3d_master_mat = ensure_astro_volume_master_material(atlas_tex)
                    parent = vol3d_master_mat
                vol_mi = ensure_astro_volume_instance(
                    parent, mat_folder, f"MI_Vol3D_{xid}_{name}", atlas_tex, vspec
                )
            bx, by, bz = vspec["box_size_m"]
            max_b = max(bx, by, bz)
            target_diam_cm = radius_km * 2.10 * 100000.0
            sx = (bx / max_b) * (target_diam_cm / 100.0)
            sy = (by / max_b) * (target_diam_cm / 100.0)
            sz = (bz / max_b) * (target_diam_cm / 100.0)
            # X03 针状星系略微斜倾 28° 复刻 Blender 观测基准对角构图；其余保持规范水平对齐
            vol_rot = ue.Rotator(0.0, 0.0, -28.0) if xid == "X03" else ue.Rotator(0.0, 0.0, 0.0)
            va = actors.spawn_actor_from_class(ue.StaticMeshActor, center, vol_rot)
            va.set_actor_label(f"{xid}_{name}_Vol3D")
            va.set_editor_property("tags", ["ExtragalacticBody", f"ExtragalacticBody_{xid}"])
            va.set_actor_scale3d(ue.Vector(sx, sy, sz))
            vc = va.static_mesh_component
            vc.set_static_mesh(vol3d_box_mesh)
            vc.set_material(0, vol_mi)
            vc.set_collision_profile_name("NoCollision")
            vc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            vc.set_cast_shadow(False)
            vc.set_editor_property("bounds_scale", 8.0)
            continue

        glb_stem = cfg["glb"]
        meshes = import_glb_hd(DERIVED_HERO36 / f"{glb_stem}.glb", "Extragalactic")
        x01_disk_mats, x01_core_mat = ensure_x01_additive_materials() if xid == "X01" else (None, None)
        node_map = {item["new_name"]: item for item in meta.get(glb_stem, [])}
        scale_val = cfg["scale"]
        tilt = cfg.get("tilt", (0.0, 0.0, 0.0))
        rot = ue.Rotator(pitch=tilt[0], yaw=tilt[1], roll=tilt[2])

        for m_idx, mesh_asset in enumerate(meshes):
            m_name = mesh_asset.get_name()
            info = node_map.get(m_name, {})
            t_vec = info.get("translation", [0.0, 0.0, 0.0])
            bbox = mesh_asset.get_bounding_box()
            local_ctr = ue.Vector(
                0.5 * (bbox.min.x + bbox.max.x),
                0.5 * (bbox.min.y + bbox.max.y),
                0.5 * (bbox.min.z + bbox.max.z),
            )
            is_baked = (local_ctr.x ** 2 + local_ctr.y ** 2 + local_ctr.z ** 2) > 25.0
            world_pos = center if is_baked else (center + gltf_to_ue(t_vec, 100.0 * scale_val))

            a = actors.spawn_actor_from_class(ue.StaticMeshActor, world_pos, rot)
            a.set_actor_label(f"{xid}_{name}_{m_idx:03d}")
            a.set_editor_property("tags", ["ExtragalacticBody", f"ExtragalacticBody_{xid}"])
            a.set_actor_scale3d(ue.Vector(scale_val, scale_val, scale_val))
            comp = a.static_mesh_component
            comp.set_static_mesh(mesh_asset)
            if xid == "X01" and x01_disk_mats:
                # Part00..02 为旋臂星盘贴图薄片（加法自发光零黑底），其余为中央暖金核球柔光壳
                if m_idx < len(x01_disk_mats):
                    comp.set_material(0, x01_disk_mats[m_idx])
                else:
                    comp.set_material(0, x01_core_mat)
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            comp.set_cast_shadow(False)
            comp.set_editor_property("bounds_scale", 8.0)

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
        glow.set_actor_label(f"ExtragalacticShipBayLight_{idx}")
        glow.set_editor_property("tags", ["V7_HabitatLight"])
        pc = glow.get_component_by_class(ue.PointLightComponent)
        pc.set_mobility(ue.ComponentMobility.MOVABLE)
        pc.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
        pc.set_intensity(18.0)
        pc.set_attenuation_radius(19000.0)
        pc.set_light_color(ue.LinearColor(1.0, 0.72, 0.34, 1.0))
        pc.set_cast_shadows(False)

    ps = actors.spawn_actor_from_class(
        ue.PlayerStart, ue.Vector(0, -160000, 60000), ue.Rotator(pitch=-18, yaw=90, roll=0)
    )
    ps.set_actor_label("ExtragalacticStart")

    map_path = "/Game/Voyage/Maps/Extragalactic_Cruise"
    install_layer_ship(world, "Extragalactic_Cruise")
    if not levels.save_map(world, map_path):
        raise RuntimeError("河外星系地图保存失败")
    ue.log(f"河外星系全 8 真三维星系地图已保存：{map_path}（{len(actors.get_all_level_actors())} 个演员）")


if __name__ == "__main__":
    main()
