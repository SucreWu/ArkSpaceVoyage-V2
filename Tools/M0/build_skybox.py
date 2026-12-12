"""共享深空银河穹顶、SkyLight 与基础后处理工具，供 E04/E06/K09/RigCheck 复用。"""

import unreal as ue

from m0_assets import PROJECT, REGISTRY


SKY_FOLDER = "/Game/Voyage/Shared/Sky"
SKY_TEX_PATH = f"{SKY_FOLDER}/T_E01_MilkyWay"
SKY_MAT_PATH = f"{SKY_FOLDER}/M_DeepSpaceSky"
SKY_SOURCE = PROJECT / "ArtSource" / "Derived" / "M0" / "E01" / "T_E01_MilkyWay.png"


def import_starfield():
    """独立刷新所有地图共用的全天图，保留已有动态材质和关卡引用。"""
    if not SKY_SOURCE.is_file():
        raise RuntimeError("缺少 E01 全天图，请在 Blender 后台运行 Tools/M0/bake_starfield.py")
    REGISTRY.make_directory(SKY_FOLDER)
    task = ue.AssetImportTask()
    task.filename = str(SKY_SOURCE)
    task.destination_path = SKY_FOLDER
    task.destination_name = "T_E01_MilkyWay"
    task.automated = True
    task.replace_existing = True
    task.save = False
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = next((obj for obj in task.get_objects() if obj.get_name() == task.destination_name), None)
    if tex is None:
        raise RuntimeError(f"银河贴图导入失败：{SKY_TEX_PATH}")
    # 天穹环绕玩家，离镜头很远，不允许按空间距离错误降级。安卓 ASTC 6×6 含全套多级纹理约 19 MiB。
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_SKYBOX)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("max_texture_size", 8192)
    tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGH)
    tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_SHARPEN1)
    tex.set_editor_property("filter", ue.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
    if not REGISTRY.save_loaded_asset(tex, False):
        raise RuntimeError(f"银河贴图保存失败：{SKY_TEX_PATH}")
    ue.log(f"已刷新共用银河天穹：{tex.get_path_name()}")
    return tex


def ensure_sky_material():
    tex = REGISTRY.load_asset(SKY_TEX_PATH) if REGISTRY.does_asset_exist(SKY_TEX_PATH) else None
    if tex is None or tex.get_editor_property("max_texture_size") < 8192:
        tex = import_starfield()

    mat = REGISTRY.load_asset(SKY_MAT_PATH) if REGISTRY.does_asset_exist(SKY_MAT_PATH) else None
    if mat is None:
        mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_DeepSpaceSky", SKY_FOLDER, ue.Material, ue.MaterialFactoryNew()
        )
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    sample = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -460, 0)
    sample.set_editor_property("texture", tex)
    sample.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    brightness = lib.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -460, 220)
    brightness.set_editor_property("parameter_name", "StarfieldBrightness")
    brightness.set_editor_property("default_value", 0.52)

    mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 60)
    # TextureSample 默认输出针脚名称为空字符串 ""（即 RGB 通道）
    ok1 = lib.connect_material_expressions(sample, "", mul, "A")
    ok2 = lib.connect_material_expressions(brightness, "", mul, "B")
    ok3 = lib.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    if not (ok1 and ok2 and ok3):
        raise RuntimeError(f"深空材质连线失败：ok1={ok1}, ok2={ok2}, ok3={ok3}")

    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError(f"深空材质保存失败：{SKY_MAT_PATH}")
    return mat


def spawn_space_environment(
    actors,
    sky_scale=24000.0,
    sky_rotation=None,
    skylight_intensity=1.6,
    skylight_color=(0.76, 0.87, 1.0),
    lower_hemi_color=(0.04, 0.06, 0.10),
    exposure_bias=0.45,
    bloom_intensity=0.45,
):
    sky_mat = ensure_sky_material()
    sphere = ue.load_asset("/Engine/BasicShapes/Sphere")
    sky = actors.spawn_actor_from_class(
        ue.StaticMeshActor,
        ue.Vector(0, 0, 0),
        sky_rotation or ue.Rotator(pitch=-26.0, yaw=-18.0, roll=26.0),
    )
    sky.set_actor_label("DeepSpaceMilkyWay")
    sky.set_editor_property("tags", ["DeepSpaceSky"])
    sky.set_actor_scale3d(ue.Vector(sky_scale, sky_scale, sky_scale))
    comp = sky.static_mesh_component
    comp.set_static_mesh(sphere)
    comp.set_material(0, sky_mat)
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    comp.set_cast_shadow(False)
    comp.set_editor_property("bAffectDistanceFieldLighting", False)
    comp.set_editor_property("bounds_scale", 8.0)

    # SkyLight 捕获深空银河与天体反射，为金属船体提供真实的冷暖环境高光与暗部层次。
    skylight = actors.spawn_actor_from_class(ue.SkyLight, ue.Vector(0, 0, 0))
    skylight.set_actor_label("DeepSpaceSkyLight")
    sl = skylight.light_component
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_editor_property("source_type", ue.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sl.set_editor_property("real_time_capture", False)
    sl.set_editor_property("sky_distance_threshold", 400000.0)
    sl.set_editor_property("lower_hemisphere_is_black", False)
    sl.set_editor_property("lower_hemisphere_color", ue.LinearColor(*lower_hemi_color, 1.0))
    sl.set_intensity(skylight_intensity)
    sl.set_light_color(ue.LinearColor(*skylight_color, 1.0))
    sl.set_cast_shadows(False)

    # 全局无边界后处理：锁定手动曝光 + 柔和辉光，适配 Android Mobile HDR。
    ppv = actors.spawn_actor_from_class(ue.PostProcessVolume, ue.Vector(0, 0, 0))
    ppv.set_actor_label("SpacePostProcess")
    ppv.set_editor_property("unbound", True)
    settings = ppv.get_editor_property("settings")
    settings.set_editor_properties({
        "override_auto_exposure_method": True,
        "auto_exposure_method": ue.AutoExposureMethod.AEM_MANUAL,
        "override_auto_exposure_apply_physical_camera_exposure": True,
        "auto_exposure_apply_physical_camera_exposure": False,
        "override_auto_exposure_bias": True,
        "auto_exposure_bias": exposure_bias,
        "override_bloom_intensity": True,
        "bloom_intensity": bloom_intensity,
        "override_bloom_threshold": True,
        "bloom_threshold": 1.15,
        "override_vignette_intensity": True,
        "vignette_intensity": 0.16,
    })
    ppv.set_editor_property("settings", settings)
    return sky, skylight, ppv
