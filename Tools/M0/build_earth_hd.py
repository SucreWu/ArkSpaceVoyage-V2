"""构建 4K 级多壳层轨道地球材质体系（地表 + 海洋镜面遮罩 + 独立 MODIS 浮云壳 + 日侧瑞利蓝大气光晕）。"""

import math
import unreal as ue

from m0_assets import DERIVED, PROJECT, REGISTRY


EARTH_FOLDER = "/Game/Voyage/Shared/EarthHD"
SRC_DIR = PROJECT / "ArtSource" / "Derived" / "Hero36"

TEX_ALBEDO_PATH = f"{EARTH_FOLDER}/T_Earth_Albedo_4K"
TEX_MASK_PATH = f"{EARTH_FOLDER}/T_Earth_OceanMask_4K"
TEX_CLOUDS_PATH = f"{EARTH_FOLDER}/T_Earth_Clouds_2K"

MAT_SURFACE_PATH = f"{EARTH_FOLDER}/M_EarthSurfaceHD"
MAT_CLOUDS_PATH = f"{EARTH_FOLDER}/M_EarthCloudsHD"
MAT_ATMOS_PATH = f"{EARTH_FOLDER}/M_EarthAtmosphereHD"


def _connect(lib, src, src_pin, dst, dst_pin):
    ok = lib.connect_material_expressions(src, src_pin, dst, dst_pin)
    if not ok:
        raise RuntimeError(f"地球材质连线失败：{src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def _connect_prop(lib, src, src_pin, prop):
    ok = lib.connect_material_property(src, src_pin, prop)
    if not ok:
        raise RuntimeError(f"地球材质属性连线失败：{src.get_name()}.{src_pin} -> {prop}")


def _import_texture(filename, asset_name, srgb, max_size, is_mask=False):
    src = SRC_DIR / filename
    if not src.is_file():
        raise RuntimeError(f"缺少高清地球贴图：{src}")
    dest_path = f"{EARTH_FOLDER}/{asset_name}"
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = EARTH_FOLDER
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = REGISTRY.load_asset(dest_path)
    if tex is None:
        raise RuntimeError(f"地球贴图导入失败：{dest_path}")

    tex.set_editor_property(
        "compression_settings",
        ue.TextureCompressionSettings.TC_MASKS if is_mask else ue.TextureCompressionSettings.TC_DEFAULT,
    )
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGHEST)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_CINEMATIC)
    tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_SHARPEN2)
    tex.set_editor_property("filter", ue.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
    if not REGISTRY.save_loaded_asset(tex, False):
        raise RuntimeError(f"地球贴图保存失败：{dest_path}")
    return tex


def _get_or_create_material(name):
    path = f"{EARTH_FOLDER}/{name}"
    mat = REGISTRY.load_asset(path) if REGISTRY.does_asset_exist(path) else None
    if mat is None:
        mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            name, EARTH_FOLDER, ue.Material, ue.MaterialFactoryNew()
        )
    return mat, path


def sun_to_dir_from_rotator(pitch_deg, yaw_deg):
    """由太阳方向光旋转计算“指向太阳”的单位向量（方向光照射方向取反）。"""
    p = math.radians(pitch_deg)
    y = math.radians(yaw_deg)
    fx = math.cos(p) * math.cos(y)
    fy = math.cos(p) * math.sin(y)
    fz = math.sin(p)
    return (-fx, -fy, -fz)


def ensure_earth_hd_materials(sun_to_dir=(-0.541, -0.601, 0.588)):
    REGISTRY.make_directory(EARTH_FOLDER)
    tex_albedo = _import_texture("T_S04_Earth_Albedo_5K.png", "T_Earth_Albedo_4K", srgb=True, max_size=8192, is_mask=False)
    tex_mask = _import_texture("T_S04_Earth_OceanMask_5K.png", "T_Earth_OceanMask_4K", srgb=False, max_size=8192, is_mask=True)
    tex_clouds = _import_texture("T_S04_Earth_Clouds_2K.png", "T_Earth_Clouds_2K", srgb=True, max_size=4096, is_mask=False)

    lib = ue.MaterialEditingLibrary

    # 1. M_EarthSurfaceHD：4K 地表 + 真实海洋镜面反光（global-mask: 0=海, 1=陆）+ 临边轻薄大气雾化
    mat_surf, surf_path = _get_or_create_material("M_EarthSurfaceHD")
    lib.delete_all_material_expressions(mat_surf)
    mat_surf.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat_surf.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat_surf.set_editor_property("two_sided", False)

    samp_alb = lib.create_material_expression(mat_surf, ue.MaterialExpressionTextureSample, -760, -180)
    samp_alb.set_editor_property("texture", tex_albedo)
    samp_alb.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    alb_boost = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -760, -20)
    alb_boost.set_editor_property("r", 1.12)
    alb_mul = lib.create_material_expression(mat_surf, ue.MaterialExpressionMultiply, -500, -140)
    _connect(lib, samp_alb, "", alb_mul, "A")
    _connect(lib, alb_boost, "", alb_mul, "B")

    # 极轻的地表临边瑞利蓝雾，让海陆轮廓向地平线自然过渡
    fresnel_surf = lib.create_material_expression(mat_surf, ue.MaterialExpressionFresnel, -760, 80)
    fresnel_surf.set_editor_property("exponent", 3.8)
    fresnel_surf.set_editor_property("base_reflect_fraction", 0.0)
    haze_col = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant3Vector, -760, 200)
    haze_col.set_editor_property("constant", ue.LinearColor(0.08, 0.22, 0.48, 1.0))
    haze_mul = lib.create_material_expression(mat_surf, ue.MaterialExpressionMultiply, -500, 120)
    _connect(lib, fresnel_surf, "", haze_mul, "A")
    _connect(lib, haze_col, "", haze_mul, "B")

    base_add = lib.create_material_expression(mat_surf, ue.MaterialExpressionAdd, -260, -80)
    _connect(lib, alb_mul, "", base_add, "A")
    _connect_prop(lib, base_add, "", ue.MaterialProperty.MP_BASE_COLOR)
    _connect(lib, haze_mul, "", base_add, "B")

    # 海洋镜面（Mask=0 -> Roughness 0.24, Specular 0.78）vs 陆地哑光（Mask=1 -> Roughness 0.88, Specular 0.24）
    samp_mask = lib.create_material_expression(mat_surf, ue.MaterialExpressionTextureSample, -760, 360)
    samp_mask.set_editor_property("texture", tex_mask)
    samp_mask.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)

    r_ocean = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -560, 300)
    r_ocean.set_editor_property("r", 0.24)
    r_land = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -560, 380)
    r_land.set_editor_property("r", 0.88)
    r_lerp = lib.create_material_expression(mat_surf, ue.MaterialExpressionLinearInterpolate, -280, 320)
    _connect(lib, r_ocean, "", r_lerp, "A")
    _connect(lib, r_land, "", r_lerp, "B")
    _connect(lib, samp_mask, "R", r_lerp, "Alpha")
    _connect_prop(lib, r_lerp, "", ue.MaterialProperty.MP_ROUGHNESS)

    s_ocean = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -560, 480)
    s_ocean.set_editor_property("r", 0.78)
    s_land = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -560, 560)
    s_land.set_editor_property("r", 0.24)
    s_lerp = lib.create_material_expression(mat_surf, ue.MaterialExpressionLinearInterpolate, -280, 480)
    _connect(lib, s_ocean, "", s_lerp, "A")
    _connect(lib, s_land, "", s_lerp, "B")
    _connect(lib, samp_mask, "R", s_lerp, "Alpha")
    _connect_prop(lib, s_lerp, "", ue.MaterialProperty.MP_SPECULAR)

    m_const = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -280, 620)
    m_const.set_editor_property("r", 0.02)
    _connect_prop(lib, m_const, "", ue.MaterialProperty.MP_METALLIC)

    # 极弱暗面微光（0.028），避免夜侧成死黑空洞，同时保留鲜明晨昏线
    night_gain = lib.create_material_expression(mat_surf, ue.MaterialExpressionConstant, -500, -280)
    night_gain.set_editor_property("r", 0.028)
    night_emissive = lib.create_material_expression(mat_surf, ue.MaterialExpressionMultiply, -260, -240)
    _connect(lib, samp_alb, "", night_emissive, "A")
    _connect(lib, night_gain, "", night_emissive, "B")
    _connect_prop(lib, night_emissive, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    lib.recompile_material(mat_surf)
    if not REGISTRY.save_loaded_asset(mat_surf, False):
        raise RuntimeError(f"地球地表材质保存失败：{surf_path}")

    # 2. M_EarthCloudsHD：2K MODIS 独立悬浮云层，解析太阳晨昏线着色，零移动端透明光照开销
    mat_cloud, cloud_path = _get_or_create_material("M_EarthCloudsHD")
    lib.delete_all_material_expressions(mat_cloud)
    mat_cloud.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat_cloud.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat_cloud.set_editor_property("two_sided", False)

    samp_cloud = lib.create_material_expression(mat_cloud, ue.MaterialExpressionTextureSample, -780, -140)
    samp_cloud.set_editor_property("texture", tex_clouds)
    samp_cloud.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    vn_c = lib.create_material_expression(mat_cloud, ue.MaterialExpressionVertexNormalWS, -780, 120)
    sun_c = lib.create_material_expression(mat_cloud, ue.MaterialExpressionVectorParameter, -780, 240)
    sun_c.set_editor_property("parameter_name", "SunDirection")
    sun_c.set_editor_property("default_value", ue.LinearColor(sun_to_dir[0], sun_to_dir[1], sun_to_dir[2], 1.0))

    ndotl_c = lib.create_material_expression(mat_cloud, ue.MaterialExpressionDotProduct, -540, 160)
    _connect(lib, vn_c, "", ndotl_c, "A")
    _connect(lib, sun_c, "", ndotl_c, "B")

    wrap_bias = lib.create_material_expression(mat_cloud, ue.MaterialExpressionConstant, -540, 280)
    wrap_bias.set_editor_property("r", 0.14)
    wrap_add = lib.create_material_expression(mat_cloud, ue.MaterialExpressionAdd, -380, 180)
    _connect(lib, ndotl_c, "", wrap_add, "A")
    _connect(lib, wrap_bias, "", wrap_add, "B")

    wrap_scale = lib.create_material_expression(mat_cloud, ue.MaterialExpressionConstant, -380, 300)
    wrap_scale.set_editor_property("r", 1.55)
    wrap_mul = lib.create_material_expression(mat_cloud, ue.MaterialExpressionMultiply, -220, 180)
    _connect(lib, wrap_add, "", wrap_mul, "A")
    _connect(lib, wrap_scale, "", wrap_mul, "B")

    day_clamp = lib.create_material_expression(mat_cloud, ue.MaterialExpressionClamp, -80, 180)
    day_clamp.set_editor_property("min_default", 0.03)
    day_clamp.set_editor_property("max_default", 1.15)
    _connect(lib, wrap_mul, "", day_clamp, "")

    cloud_tint = lib.create_material_expression(mat_cloud, ue.MaterialExpressionConstant3Vector, -220, -60)
    cloud_tint.set_editor_property("constant", ue.LinearColor(0.98, 1.01, 1.06, 1.0))
    cloud_em = lib.create_material_expression(mat_cloud, ue.MaterialExpressionMultiply, 80, 20)
    _connect(lib, cloud_tint, "", cloud_em, "A")
    _connect(lib, day_clamp, "", cloud_em, "B")
    _connect_prop(lib, cloud_em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    op_boost = lib.create_material_expression(mat_cloud, ue.MaterialExpressionConstant, -540, -240)
    op_boost.set_editor_property("r", 0.92)
    op_mul = lib.create_material_expression(mat_cloud, ue.MaterialExpressionMultiply, -300, -180)
    _connect(lib, samp_cloud, "R", op_mul, "A")
    _connect(lib, op_boost, "", op_mul, "B")
    op_clamp = lib.create_material_expression(mat_cloud, ue.MaterialExpressionClamp, -100, -180)
    op_clamp.set_editor_property("min_default", 0.0)
    op_clamp.set_editor_property("max_default", 0.92)
    _connect(lib, op_mul, "", op_clamp, "")
    _connect_prop(lib, op_clamp, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat_cloud)
    if not REGISTRY.save_loaded_asset(mat_cloud, False):
        raise RuntimeError(f"地球云层材质保存失败：{cloud_path}")

    # 3. M_EarthAtmosphereHD：日侧临边瑞利蓝光晕（Additive Fresnel）
    mat_atm, atm_path = _get_or_create_material("M_EarthAtmosphereHD")
    lib.delete_all_material_expressions(mat_atm)
    mat_atm.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat_atm.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat_atm.set_editor_property("two_sided", False)

    fresnel_a = lib.create_material_expression(mat_atm, ue.MaterialExpressionFresnel, -620, -120)
    fresnel_a.set_editor_property("exponent", 3.3)
    fresnel_a.set_editor_property("base_reflect_fraction", 0.0)

    vn_a = lib.create_material_expression(mat_atm, ue.MaterialExpressionVertexNormalWS, -780, 120)
    sun_a = lib.create_material_expression(mat_atm, ue.MaterialExpressionVectorParameter, -780, 240)
    sun_a.set_editor_property("parameter_name", "SunDirection")
    sun_a.set_editor_property("default_value", ue.LinearColor(sun_to_dir[0], sun_to_dir[1], sun_to_dir[2], 1.0))
    ndotl_a = lib.create_material_expression(mat_atm, ue.MaterialExpressionDotProduct, -540, 160)
    _connect(lib, vn_a, "", ndotl_a, "A")
    _connect(lib, sun_a, "", ndotl_a, "B")

    a_bias = lib.create_material_expression(mat_atm, ue.MaterialExpressionConstant, -540, 280)
    a_bias.set_editor_property("r", 0.28)
    a_add = lib.create_material_expression(mat_atm, ue.MaterialExpressionAdd, -380, 180)
    _connect(lib, ndotl_a, "", a_add, "A")
    _connect(lib, a_bias, "", a_add, "B")

    a_clamp = lib.create_material_expression(mat_atm, ue.MaterialExpressionClamp, -220, 180)
    a_clamp.set_editor_property("min_default", 0.05)
    a_clamp.set_editor_property("max_default", 1.0)
    _connect(lib, a_add, "", a_clamp, "")

    rim_sun = lib.create_material_expression(mat_atm, ue.MaterialExpressionMultiply, -60, 20)
    _connect(lib, fresnel_a, "", rim_sun, "A")
    _connect(lib, a_clamp, "", rim_sun, "B")

    atm_col = lib.create_material_expression(mat_atm, ue.MaterialExpressionConstant3Vector, -60, -140)
    atm_col.set_editor_property("constant", ue.LinearColor(0.20, 0.58, 1.48, 1.0))
    atm_em = lib.create_material_expression(mat_atm, ue.MaterialExpressionMultiply, 140, -40)
    _connect(lib, atm_col, "", atm_em, "A")
    _connect(lib, rim_sun, "", atm_em, "B")
    _connect_prop(lib, atm_em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    lib.recompile_material(mat_atm)
    if not REGISTRY.save_loaded_asset(mat_atm, False):
        raise RuntimeError(f"地球大气材质保存失败：{atm_path}")

    return mat_surf, mat_cloud, mat_atm
