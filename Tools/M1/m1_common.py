"""M1 太阳系 16 天体与 P3/P4/P5 勘察关卡共享导入与材质工具（全量纯 ASCII、零 Nanite、最高清贴图门禁）。"""

import json
import struct
from pathlib import Path
import unreal as ue


PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
DERIVED_M0 = PROJECT / "ArtSource" / "Derived" / "M0"
DERIVED_M1 = PROJECT / "ArtSource" / "Derived" / "M1"
DERIVED_HERO36 = PROJECT / "ArtSource" / "Derived" / "Hero36"
REGISTRY = ue.get_editor_subsystem(ue.EditorAssetSubsystem)


def _connect(lib, src, src_pin, dst, dst_pin):
    if not lib.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"材质连线失败：{src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def _connect_prop(lib, src, src_pin, prop):
    if not lib.connect_material_property(src, src_pin, prop):
        raise RuntimeError(f"材质属性连线失败：{src.get_name()}.{src_pin} -> {prop}")


def _get_or_create_mat(folder, name):
    REGISTRY.make_directory(folder)
    path = f"{folder}/{name}"
    mat = REGISTRY.load_asset(path) if REGISTRY.does_asset_exist(path) else None
    if mat is None:
        mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, ue.Material, ue.MaterialFactoryNew()
        )
    return mat, path


def import_glb_hd(source: Path, dest_group: str, enforce_never_stream=True):
    """通用纯 ASCII GLB 导入器：强制关 Nanite，并为所有内嵌贴图强制开启 Trilinear + TCQ_HIGHEST + NeverStream。"""
    if not source.is_file():
        raise FileNotFoundError(f"缺少派生 GLB：{source}")
    filename = source.stem
    base = f"/Game/Voyage/{dest_group}"
    folder = f"{base}/{filename}"
    with source.open("rb") as stream:
        stream.seek(12)
        length, chunk_type = struct.unpack("<II", stream.read(8))
        if chunk_type != 0x4E4F534A:
            raise ValueError(f"GLB 缺少 JSON 头：{source}")
        doc = json.loads(stream.read(length))

    nodes = [n["name"] for n in doc.get("nodes", []) if "mesh" in n]
    if not nodes:
        raise ValueError(f"GLB 无可导入网格：{source}")
    names = [filename] if len(nodes) == 1 else nodes
    mesh_paths = [f"{folder}/StaticMeshes/{name}" for name in names]
    tex_paths = [f"{folder}/Textures/{im['name']}" for im in doc.get("images", []) if im.get("name")]

    if not all(p.isascii() for p in mesh_paths + tex_paths):
        raise ValueError(f"GLB 含非 ASCII 标识：{source}")

    disk_meshes = [PROJECT / "Content" / (p.removeprefix("/Game/") + ".uasset") for p in mesh_paths]
    if any(not d.is_file() or d.stat().st_mtime < source.stat().st_mtime for d in disk_meshes):
        task = ue.AssetImportTask()
        task.filename = str(source)
        task.destination_path = base
        task.automated = True
        task.replace_existing = True
        task.save = True
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    meshes = []
    sm_editor = ue.get_default_object(ue.StaticMeshEditorSubsystem)
    for mp in mesh_paths:
        m = REGISTRY.load_asset(mp)
        if m is None:
            raise RuntimeError(f"网格导入缺失：{mp}")
        ns = sm_editor.get_nanite_settings(m)
        if ns.enabled:
            ns.enabled = False
            sm_editor.set_nanite_settings(m, ns, True)
            REGISTRY.save_loaded_asset(m, False)
        meshes.append(m)

    # 识别 GLB 中真正作为 normalTexture 的图像名称，避免像海王星这类蓝色行星贴图被 UE 误判为 TC_NORMALMAP（变荧光黄）
    normal_img_names = set()
    tex_list = doc.get("textures", [])
    img_list = doc.get("images", [])
    for mat_doc in doc.get("materials", []):
        nt = mat_doc.get("normalTexture")
        if isinstance(nt, dict) and "index" in nt:
            t_idx = nt["index"]
            if 0 <= t_idx < len(tex_list):
                s_idx = tex_list[t_idx].get("source")
                if isinstance(s_idx, int) and 0 <= s_idx < len(img_list):
                    nm = img_list[s_idx].get("name")
                    if nm:
                        normal_img_names.add(nm)

    # 扫描该导入目录下全部 StaticMesh（禁用 Nanite）与 Texture2D（兼容 Interchange 重命名，锁高清不糊并校正色彩压缩格式）
    ar = ue.AssetRegistryHelpers.get_asset_registry()
    ar.scan_paths_synchronous([folder], True)
    for entry in ar.get_assets_by_path(folder, recursive=True):
        cls_name = str(entry.asset_class_path.asset_name)
        if cls_name == "StaticMesh":
            sm = entry.get_asset()
            if isinstance(sm, ue.StaticMesh):
                ns = sm_editor.get_nanite_settings(sm)
                if ns.enabled:
                    ns.enabled = False
                    sm_editor.set_nanite_settings(sm, ns, True)
                    REGISTRY.save_loaded_asset(sm, False)
            continue
        if cls_name != "Texture2D":
            continue
        tex = entry.get_asset()
        if isinstance(tex, ue.Texture2D):
            changed = False
            t_name = tex.get_name()
            is_normal_tex = any(t_name == nm or t_name.startswith(nm + "_") for nm in normal_img_names)
            if not is_normal_tex:
                if tex.get_editor_property("compression_settings") == ue.TextureCompressionSettings.TC_NORMALMAP:
                    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
                    tex.set_editor_property("srgb", True)
                    changed = True
            if enforce_never_stream and not tex.get_editor_property("never_stream"):
                tex.set_editor_property("never_stream", True)
                changed = True
            if tex.get_editor_property("compression_quality") != ue.TextureCompressionQuality.TCQ_HIGHEST:
                tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGHEST)
                changed = True
            if tex.get_editor_property("filter") != ue.TextureFilter.TF_TRILINEAR:
                tex.set_editor_property("filter", ue.TextureFilter.TF_TRILINEAR)
                changed = True
            if tex.get_editor_property("lod_group") != ue.TextureGroup.TEXTUREGROUP_CINEMATIC:
                tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_CINEMATIC)
                changed = True
            if tex.get_editor_property("mip_gen_settings") != ue.TextureMipGenSettings.TMGS_SHARPEN2:
                tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_SHARPEN2)
                changed = True
            if changed:
                REGISTRY.save_loaded_asset(tex, False)
    return meshes


def import_png_hd(
    src: Path,
    folder: str,
    asset_name: str,
    srgb=True,
    max_size=8192,
    is_normal=False,
    addr_x=ue.TextureAddress.TA_WRAP,
    addr_y=ue.TextureAddress.TA_CLAMP,
):
    if not src.is_file():
        raise FileNotFoundError(f"缺少贴图：{src}")
    REGISTRY.make_directory(folder)
    dest = f"{folder}/{asset_name}"
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = REGISTRY.load_asset(dest)
    if tex is None:
        raise RuntimeError(f"贴图导入失败：{dest}")
    if is_normal:
        tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGHEST)
    tex.set_editor_property("filter", ue.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_CINEMATIC)
    tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_SHARPEN2)
    tex.set_editor_property("address_x", addr_x)
    tex.set_editor_property("address_y", addr_y)
    REGISTRY.save_loaded_asset(tex, False)
    return tex


def _ensure_planet_master_material(folder, name, default_albedo, default_normal=None):
    """构建共享 4K 行星主材质（所有行星通过 MaterialInstanceConstant 共享同一着色器变体，零重复编译、切星瞬显）。"""
    mat, _ = _get_or_create_mat(folder, name)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)

    p_alb = lib.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -520, -140)
    p_alb.set_editor_property("parameter_name", "AlbedoMap")
    p_alb.set_editor_property("texture", default_albedo)
    p_alb.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    _connect_prop(lib, p_alb, "", ue.MaterialProperty.MP_BASE_COLOR)

    p_rough = lib.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -320, 40)
    p_rough.set_editor_property("parameter_name", "RoughnessVal")
    p_rough.set_editor_property("default_value", 0.88)
    _connect_prop(lib, p_rough, "", ue.MaterialProperty.MP_ROUGHNESS)

    sp_const = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -320, 140)
    sp_const.set_editor_property("r", 0.08)
    _connect_prop(lib, sp_const, "", ue.MaterialProperty.MP_SPECULAR)

    if default_normal is not None:
        p_nrm = lib.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -520, 240)
        p_nrm.set_editor_property("parameter_name", "NormalMap")
        p_nrm.set_editor_property("texture", default_normal)
        p_nrm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _connect_prop(lib, p_nrm, "", ue.MaterialProperty.MP_NORMAL)

    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_hd_planet_material(folder, name, albedo_tex, normal_tex=None, roughness=0.88):
    """100% 忠实还原源 Blender 4K 行星表面：通过共享主材质的 MaterialInstanceConstant 零开销实例化，无染色、无外圈。"""
    master_name = "M_PlanetHD_NormalMaster" if normal_tex is not None else "M_PlanetHD_Master"
    master_path = f"{folder}/{master_name}"
    master = REGISTRY.load_asset(master_path) if REGISTRY.does_asset_exist(master_path) else None
    if master is None:
        master = _ensure_planet_master_material(folder, master_name, albedo_tex, normal_tex)

    mi_name = name.replace("M_", "MI_", 1) if name.startswith("M_") else f"MI_{name}"
    mi_path = f"{folder}/{mi_name}"
    REGISTRY.make_directory(folder)
    mi = REGISTRY.load_asset(mi_path) if REGISTRY.does_asset_exist(mi_path) else None
    if mi is None:
        mi = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew()
        )
    lib = ue.MaterialEditingLibrary
    lib.set_material_instance_parent(mi, master)
    lib.set_material_instance_texture_parameter_value(mi, "AlbedoMap", albedo_tex)
    lib.set_material_instance_scalar_parameter_value(mi, "RoughnessVal", float(roughness))
    if normal_tex is not None:
        lib.set_material_instance_texture_parameter_value(mi, "NormalMap", normal_tex)
    lib.update_material_instance(mi)
    REGISTRY.save_loaded_asset(mi, False)
    return mi


def ensure_simple_emissive_material(folder, name, color_rgb, blend_mode=ue.BlendMode.BLEND_OPAQUE, opacity=1.0, two_sided=False):
    mat, path = _get_or_create_mat(folder, name)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", two_sided)
    col = lib.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -300, 0)
    col.set_editor_property("constant", ue.LinearColor(*color_rgb, 1.0))
    _connect_prop(lib, col, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    if blend_mode == ue.BlendMode.BLEND_TRANSLUCENT:
        op = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -300, 160)
        op.set_editor_property("r", float(opacity))
        _connect_prop(lib, op, "", ue.MaterialProperty.MP_OPACITY)
    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_fresnel_rim_material(folder, name, rim_rgb, exponent=3.6, sun_to_dir=(-0.719, -0.562, 0.407), daylight_mod=True):
    """柔和临边大气辉光：在星球地平线(N·V≈0.25)峰值发光，外球壳外缘(N·V→0)平滑衰减至 0，彻底消除硬边圈。"""
    mat, path = _get_or_create_mat(folder, name)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)

    # N·V = Clamp(Dot(VertexNormalWS, CameraVectorWS), 0, 1)
    vn = lib.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -960, -140)
    cam = lib.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -960, 0)
    ndotv = lib.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, -80)
    _connect(lib, vn, "", ndotv, "A")
    _connect(lib, cam, "", ndotv, "B")
    ndotv_c = lib.create_material_expression(mat, ue.MaterialExpressionClamp, -580, -80)
    ndotv_c.set_editor_property("min_default", 0.0)
    ndotv_c.set_editor_property("max_default", 1.0)
    _connect(lib, ndotv, "", ndotv_c, "")

    # 外缘强柔化因子：pow(N·V, 3.0) 在最外轮廓(N·V→0)彻底归零，完全消除生硬壳边
    exp_out_val = 2.6 if not daylight_mod else 3.0
    exp_in_val = 5.0 if not daylight_mod else 7.5
    norm_gain = 88.0 if not daylight_mod else 220.0

    exp_out = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -580, 40)
    exp_out.set_editor_property("r", float(exp_out_val))
    pow_out = lib.create_material_expression(mat, ue.MaterialExpressionPower, -380, -40)
    _connect(lib, ndotv_c, "", pow_out, "Base")
    _connect(lib, exp_out, "", pow_out, "Exp")

    # 临边汇聚因子：pow(1 - N·V, exp_in) 在球心归零，紧贴行星地平线峰值发光
    one_minus = lib.create_material_expression(mat, ue.MaterialExpressionOneMinus, -580, -220)
    _connect(lib, ndotv_c, "", one_minus, "")
    exp_in = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -580, -320)
    exp_in.set_editor_property("r", float(exp_in_val))
    pow_in = lib.create_material_expression(mat, ue.MaterialExpressionPower, -380, -240)
    _connect(lib, one_minus, "", pow_in, "Base")
    _connect(lib, exp_in, "", pow_in, "Exp")

    band = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -200, -140)
    _connect(lib, pow_out, "", band, "A")
    _connect(lib, pow_in, "", band, "B")

    band_final = band
    if daylight_mod:
        # 日侧光照衰减，仅让受光弧发光（暗面保留极弱微光 0.06）
        sun_p = lib.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -960, 180)
        sun_p.set_editor_property("parameter_name", "SunDirection")
        sun_p.set_editor_property("default_value", ue.LinearColor(sun_to_dir[0], sun_to_dir[1], sun_to_dir[2], 1.0))
        ndotl = lib.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, 160)
        _connect(lib, vn, "", ndotl, "A")
        _connect(lib, sun_p, "", ndotl, "B")
        sun_bias = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -740, 280)
        sun_bias.set_editor_property("r", 0.30)
        sun_add = lib.create_material_expression(mat, ue.MaterialExpressionAdd, -560, 180)
        _connect(lib, ndotl, "", sun_add, "A")
        _connect(lib, sun_bias, "", sun_add, "B")
        sun_clamp = lib.create_material_expression(mat, ue.MaterialExpressionClamp, -380, 180)
        sun_clamp.set_editor_property("min_default", 0.06)
        sun_clamp.set_editor_property("max_default", 1.0)
        _connect(lib, sun_add, "", sun_clamp, "")

        band_final = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -40, 20)
        _connect(lib, band, "", band_final, "A")
        _connect(lib, sun_clamp, "", band_final, "B")

    # 峰值归一化放大，得自然柔和地平线辉光
    col = lib.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -200, 220)
    col.set_editor_property("constant", ue.LinearColor(rim_rgb[0] * norm_gain, rim_rgb[1] * norm_gain, rim_rgb[2] * norm_gain, 1.0))
    mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, 140, 40)
    _connect(lib, band_final, "", mul, "A")
    _connect(lib, col, "", mul, "B")
    _connect_prop(lib, mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_s01_faithful_materials():
    """100% 忠实还原源工程 S01-太阳.blend 的三波段自发光材质（含 HMI 精确视向临边暗化 LUT 节点链）与 184/72 条三维磁弧/日珥材质。"""
    folder = "/Game/Voyage/Solar/Materials"
    hd = DERIVED_HERO36
    t_171 = import_png_hd(hd / "T_S01_AIA171_3K.png", folder, "T_S01_AIA171_3K", srgb=True, max_size=4096)
    t_hmi_base = import_png_hd(hd / "T_S01_HMI_Base_3K.png", folder, "T_S01_HMI_Base_3K", srgb=True, max_size=4096)
    t_limb_lut = import_png_hd(
        hd / "T_S01_LimbLUT.png",
        folder,
        "T_S01_LimbLUT",
        srgb=True,
        max_size=256,
        addr_x=ue.TextureAddress.TA_CLAMP,
        addr_y=ue.TextureAddress.TA_CLAMP,
    )
    t_304 = import_png_hd(hd / "T_S01_AIA304_3K.png", folder, "T_S01_AIA304_3K", srgb=True, max_size=4096)

    # 1. AIA 171Å 热日冕（纯 1.0x 原色无任何篡改）
    m_171 = ensure_unlit_texture_material(folder, "M_S01_AIA171", t_171, brightness=1.0, two_sided=False)
    # 2. AIA 304Å 色球与过渡区（纯 1.0x 原色）
    m_304 = ensure_unlit_texture_material(folder, "M_S01_AIA304", t_304, brightness=1.0, two_sided=False)

    # 3. HMI 连续谱光球与黑子群：1:1 复刻 Blender「光球固有对比 × 视向临边曲线（中心至日缘标尺.png）」节点图！
    m_hmi, _ = _get_or_create_mat(folder, "M_S01_HMI")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(m_hmi)
    m_hmi.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    m_hmi.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    m_hmi.set_editor_property("two_sided", False)

    samp_base = lib.create_material_expression(m_hmi, ue.MaterialExpressionTextureSample, -620, -180)
    samp_base.set_editor_property("texture", t_hmi_base)
    samp_base.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    vn = lib.create_material_expression(m_hmi, ue.MaterialExpressionVertexNormalWS, -1080, 120)
    cam = lib.create_material_expression(m_hmi, ue.MaterialExpressionCameraVectorWS, -1080, 260)
    ndotv = lib.create_material_expression(m_hmi, ue.MaterialExpressionDotProduct, -880, 180)
    _connect(lib, vn, "", ndotv, "A")
    _connect(lib, cam, "", ndotv, "B")
    mu = lib.create_material_expression(m_hmi, ue.MaterialExpressionClamp, -720, 180)
    mu.set_editor_property("min_default", 0.02)
    mu.set_editor_property("max_default", 0.98)
    _connect(lib, ndotv, "", mu, "")
    half_v = lib.create_material_expression(m_hmi, ue.MaterialExpressionConstant, -720, 300)
    half_v.set_editor_property("r", 0.5)
    lut_uv = lib.create_material_expression(m_hmi, ue.MaterialExpressionAppendVector, -540, 200)
    _connect(lib, mu, "", lut_uv, "A")
    _connect(lib, half_v, "", lut_uv, "B")

    samp_lut = lib.create_material_expression(m_hmi, ue.MaterialExpressionTextureSample, -340, 140)
    samp_lut.set_editor_property("texture", t_limb_lut)
    samp_lut.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    _connect(lib, lut_uv, "", samp_lut, "UVs")

    hmi_mul = lib.create_material_expression(m_hmi, ue.MaterialExpressionMultiply, -80, -20)
    _connect(lib, samp_base, "", hmi_mul, "A")
    _connect(lib, samp_lut, "", hmi_mul, "B")
    _connect_prop(lib, hmi_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(m_hmi)
    REGISTRY.save_loaded_asset(m_hmi, False)

    # 4. 184 条 AIA 171Å 黄金热日冕磁弧 & 72 条 AIA 304Å 炽红日珥拱弧
    m_loops_171 = ensure_simple_emissive_material(
        folder, "M_S01_CoronalLoops", (1.25, 0.72, 0.14), blend_mode=ue.BlendMode.BLEND_ADDITIVE, two_sided=True
    )
    m_loops_304 = ensure_simple_emissive_material(
        folder, "M_S01_ProminenceLoops", (1.85, 0.30, 0.08), blend_mode=ue.BlendMode.BLEND_ADDITIVE, two_sided=True
    )
    return m_171, m_hmi, m_304, m_loops_171, m_loops_304


def ensure_s10_saturn_ring_3k_material(folder="/Game/Voyage/Solar/Materials"):
    """100% 忠实还原 S10-土星.blend 3072×12 径向十环微结构（D/C/B/卡西尼细环/A/恩克缝/基勒缝/F 环），双面锐利透光。"""
    t_ring = import_png_hd(
        DERIVED_HERO36 / "T_S10_RingProfile_3K.png",
        folder,
        "T_S10_RingProfile_3K",
        srgb=True,
        max_size=4096,
        addr_x=ue.TextureAddress.TA_CLAMP,
        addr_y=ue.TextureAddress.TA_CLAMP,
    )
    mat, _ = _get_or_create_mat(folder, "M_S10_SaturnRing_3K")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    samp = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -520, -60)
    samp.set_editor_property("texture", t_ring)
    samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    gain = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -520, 140)
    gain.set_editor_property("r", 1.16)
    mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -20)
    _connect(lib, samp, "", mul, "A")
    _connect(lib, gain, "", mul, "B")
    _connect_prop(lib, mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    op_clamp = lib.create_material_expression(mat, ue.MaterialExpressionClamp, -240, 180)
    op_clamp.set_editor_property("min_default", 0.0)
    op_clamp.set_editor_property("max_default", 0.98)
    _connect(lib, samp, "A", op_clamp, "")
    _connect_prop(lib, op_clamp, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_s01_sun_material():
    m_171, _, _, m_loops, _ = ensure_s01_faithful_materials()
    return m_171, m_loops


def ensure_unlit_texture_material(folder, name, tex, brightness=1.0, two_sided=True):
    mat, _ = _get_or_create_mat(folder, name)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", two_sided)
    samp = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -480, -40)
    samp.set_editor_property("texture", tex)
    samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    gain = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -480, 140)
    gain.set_editor_property("r", float(brightness))
    mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -200, 20)
    _connect(lib, samp, "", mul, "A")
    _connect(lib, gain, "", mul, "B")
    _connect_prop(lib, mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_nebula_dome_material(folder, name, tex, brightness=1.12):
    """星云弧幕透明渐隐材质（Unlit Translucent）：核心暗尘柱 100% 不透明保对比度，四周按贴图 Alpha × UV 径向平滑归零，无缝融入 3D 银河星海。"""
    mat, _ = _get_or_create_mat(folder, name)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    samp = lib.create_material_expression(mat, ue.MaterialExpressionTextureSample, -720, -120)
    samp.set_editor_property("texture", tex)
    samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    gain = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -720, 60)
    gain.set_editor_property("r", float(brightness))
    mul_em = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, -80)
    _connect(lib, samp, "", mul_em, "A")
    _connect(lib, gain, "", mul_em, "B")
    _connect_prop(lib, mul_em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # UV 径向兜底渐隐：distSq = dot(UV - 0.5, UV - 0.5), fade = Clamp((0.22 - distSq) / 0.11, 0, 1)
    uv = lib.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -980, 220)
    half2 = lib.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -980, 340)
    half2.set_editor_property("r", 0.5)
    half2.set_editor_property("g", 0.5)
    diff = lib.create_material_expression(mat, ue.MaterialExpressionSubtract, -760, 240)
    _connect(lib, uv, "", diff, "A")
    _connect(lib, half2, "", diff, "B")
    dist_sq = lib.create_material_expression(mat, ue.MaterialExpressionDotProduct, -580, 240)
    _connect(lib, diff, "", dist_sq, "A")
    _connect(lib, diff, "", dist_sq, "B")

    outer_r2 = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -580, 360)
    outer_r2.set_editor_property("r", 0.22)
    rem = lib.create_material_expression(mat, ue.MaterialExpressionSubtract, -400, 260)
    _connect(lib, outer_r2, "", rem, "A")
    _connect(lib, dist_sq, "", rem, "B")

    inv_band = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -400, 380)
    inv_band.set_editor_property("r", 9.0)
    scaled = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 280)
    _connect(lib, rem, "", scaled, "A")
    _connect(lib, inv_band, "", scaled, "B")

    uv_fade = lib.create_material_expression(mat, ue.MaterialExpressionClamp, -100, 280)
    uv_fade.set_editor_property("min_default", 0.0)
    uv_fade.set_editor_property("max_default", 1.0)
    _connect(lib, scaled, "", uv_fade, "")

    op_mul = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, 80, 180)
    _connect(lib, samp, "A", op_mul, "A")
    _connect(lib, uv_fade, "", op_mul, "B")
    _connect_prop(lib, op_mul, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_k25_dynamic_materials(radar_tex, haze_tex=None):
    """构建土卫六 K25 动态雷达显影层（受 RadarVisibility/RadarGain 驱动）与动态橙色甲烷厚霾（受 HazeOpacity 驱动）。"""
    folder = "/Game/Voyage/K25/Materials"

    # 1. M_K25_RadarReveal
    mat_r, _ = _get_or_create_mat(folder, "M_K25_RadarReveal")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat_r)
    mat_r.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat_r.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat_r.set_editor_property("two_sided", True)

    samp = lib.create_material_expression(mat_r, ue.MaterialExpressionTextureSample, -620, -100)
    samp.set_editor_property("texture", radar_tex)
    samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    gain = lib.create_material_expression(mat_r, ue.MaterialExpressionScalarParameter, -620, 120)
    gain.set_editor_property("parameter_name", "RadarGain")
    gain.set_editor_property("default_value", 1.15)

    em = lib.create_material_expression(mat_r, ue.MaterialExpressionMultiply, -320, -40)
    _connect(lib, samp, "", em, "A")
    _connect(lib, gain, "", em, "B")
    _connect_prop(lib, em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    vis = lib.create_material_expression(mat_r, ue.MaterialExpressionScalarParameter, -320, 160)
    vis.set_editor_property("parameter_name", "RadarVisibility")
    vis.set_editor_property("default_value", 0.0)
    _connect_prop(lib, vis, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat_r)
    REGISTRY.save_loaded_asset(mat_r, False)

    # 2. M_K25_MethaneHaze（可见光下厚重琥珀金橙甲烷气溶胶完全遮蔽湖岸，切至 SAR 雷达后动态穿透消散）
    mat_h, _ = _get_or_create_mat(folder, "M_K25_MethaneHaze")
    lib.delete_all_material_expressions(mat_h)
    mat_h.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat_h.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat_h.set_editor_property("two_sided", True)

    haze_tint = lib.create_material_expression(mat_h, ue.MaterialExpressionConstant3Vector, -540, -120)
    haze_tint.set_editor_property("constant", ue.LinearColor(0.86, 0.50, 0.16, 1.0))
    if haze_tex is not None:
        s_haze = lib.create_material_expression(mat_h, ue.MaterialExpressionTextureSample, -540, 40)
        s_haze.set_editor_property("texture", haze_tex)
        s_haze.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
        h_mul = lib.create_material_expression(mat_h, ue.MaterialExpressionMultiply, -260, -40)
        _connect(lib, s_haze, "", h_mul, "A")
        _connect(lib, haze_tint, "", h_mul, "B")
        _connect_prop(lib, h_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        _connect_prop(lib, haze_tint, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    haze_op = lib.create_material_expression(mat_h, ue.MaterialExpressionScalarParameter, -360, 180)
    haze_op.set_editor_property("parameter_name", "HazeOpacity")
    haze_op.set_editor_property("default_value", 0.96)
    _connect_prop(lib, haze_op, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat_h)
    REGISTRY.save_loaded_asset(mat_h, False)
    return mat_r, mat_h


def import_volume_atlas_png(src: Path, folder: str, asset_name: str, resolution=2048):
    """按指定尺寸上限导入线性体积图集，关闭流送和多级纹理以免相邻切片串色。"""
    if not src.is_file():
        raise FileNotFoundError(f"缺少体积图集贴图：{src}")
    REGISTRY.make_directory(folder)
    dest = f"{folder}/{asset_name}"
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = folder
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = REGISTRY.load_asset(dest)
    if tex is None:
        raise RuntimeError(f"体积图集导入失败：{dest}")
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("max_texture_size", resolution)
    tex.set_editor_property("compression_quality", ue.TextureCompressionQuality.TCQ_HIGHEST)
    tex.set_editor_property("filter", ue.TextureFilter.TF_BILINEAR)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_CINEMATIC)
    tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
    REGISTRY.save_loaded_asset(tex, False)
    return tex


_ASTRO_VOL3D_HLSL = r"""
float3 ro = CamPosLocal * 0.01;
float3 hitP = HitPosLocal * 0.01;
float3 rd = normalize(hitP - ro);

float3 safeRd = float3(
    abs(rd.x) < 1e-6 ? 1e-6 : rd.x,
    abs(rd.y) < 1e-6 ? 1e-6 : rd.y,
    abs(rd.z) < 1e-6 ? 1e-6 : rd.z
);
float3 invD = 1.0 / safeRd;
float3 tMin = (-0.5 - ro) * invD;
float3 tMax = ( 0.5 - ro) * invD;
float3 t1v = min(tMin, tMax);
float3 t2v = max(tMin, tMax);
float tNear = max(max(t1v.x, t1v.y), t1v.z);
float tFar  = min(min(t2v.x, t2v.y), t2v.z);

float tStart = max(tNear, 0.0);
if (tFar <= tStart)
{
    return float4(0.0, 0.0, 0.0, 0.0);
}

float numSteps = clamp(ParamsA.z, 16.0, 80.0);
float dtLocal = (tFar - tStart) / numSteps;
float dsMeters = length(rd * BoxSize) * dtLocal;

// Smooth midpoint quadrature with full trilinear slice interpolation (zero MSAA stipple grain on mobile!)
float jitter = 0.5;

const float COLS = 8.0;
const float SLICES = 64.0;
const float TILE_W = 256.0;
const float INV_SIZE = 1.0 / 2048.0;

float3 accumRGB = float3(0.0, 0.0, 0.0);
float3 trans = float3(1.0, 1.0, 1.0);
float emScale = ParamsA.x;
float denScale = ParamsA.y;
float axisMode = ParamsA.w;

int maxIters = (int)numSteps;
for (int i = 0; i < maxIters; ++i)
{
    float t = tStart + ((float)i + jitter) * dtLocal;
    float3 p = ro + rd * t + 0.5;

    float u = p.x;
    float v = (axisMode > 0.5) ? (1.0 - p.y) : (1.0 - p.z);
    float w = (axisMode > 0.5) ? p.z : p.y;

    float zf = clamp(w, 0.0, 1.0) * (SLICES - 1.0);
    float z0 = floor(zf);
    float z1 = min(z0 + 1.0, SLICES - 1.0);
    float fracZ = zf - z0;

    float lx = 1.5 + clamp(u, 0.0, 1.0) * 253.0;
    float ly = 1.5 + clamp(v, 0.0, 1.0) * 253.0;

    float c0 = fmod(z0, COLS);
    float r0 = floor(z0 / COLS);
    float2 uv0 = float2(c0 * TILE_W + lx, r0 * TILE_W + ly) * INV_SIZE;

    float c1 = fmod(z1, COLS);
    float r1 = floor(z1 / COLS);
    float2 uv1 = float2(c1 * TILE_W + lx, r1 * TILE_W + ly) * INV_SIZE;

    float4 s0 = Texture2DSampleLevel(VolAtlas, VolAtlasSampler, uv0, 0);
    float4 s1 = Texture2DSampleLevel(VolAtlas, VolAtlasSampler, uv1, 0);
    float4 s = lerp(s0, s1, fracZ);

    float3 emit = (s.rgb * s.rgb) * emScale;
    float sigma = (s.a * s.a) * denScale;

    float3 tau = sigma * AbsTint * dsMeters;
    float3 stepTrans = exp(-tau);
    float3 integ = float3(
        tau.x > 1e-4 ? (1.0 - stepTrans.x) / tau.x : (1.0 - 0.5 * tau.x),
        tau.y > 1e-4 ? (1.0 - stepTrans.y) / tau.y : (1.0 - 0.5 * tau.y),
        tau.z > 1e-4 ? (1.0 - stepTrans.z) / tau.z : (1.0 - 0.5 * tau.z)
    );
    accumRGB += trans * emit * dsMeters * integ;
    trans *= stepTrans;

    if (max(trans.x, max(trans.y, trans.z)) < 0.01)
    {
        break;
    }
}

float avgTrans = dot(trans, float3(0.3333, 0.3333, 0.3334));
return float4(accumRGB, saturate(1.0 - avgTrans));
"""


_SPIRAL_DUST = r"""
// 仅供仙女座使用。沿两个交错方向采集局部尘丝，锚定在星盘坐标中。
float3 ray = rd * BoxSize;
float3 eye = ro * BoxSize;
float3 unitRay = normalize(ray);
float veil = 0.0;
[unroll] for (int sheet = 0; sheet < 12; ++sheet)
{
    float3 n = (sheet % 2 == 0) ? float3(0.92, 0.392, 0.16) : float3(-0.392, 0.92, -0.18);
    float denom = dot(ray, n);
    float surface = (float(sheet / 2) - 2.5) * 3.34 + 0.22 * float(sheet % 3);
    float timeAt = (surface - dot(eye, n)) / (abs(denom) < 0.0001 ? 0.0001 : denom);
    float3 local = eye + ray * timeAt;
    float radius = length(local.xy);
    float altitude = local.z + 0.37;
    float angle = abs(dot(unitRay, n));
    float weight = smoothstep(0.02, 0.85, timeAt * length(ray)) * smoothstep(0.08, 0.45, angle);
    weight *= smoothstep(1.4, 4.8, radius) * (1.0 - smoothstep(9.6, 12.5, radius));
    weight *= 1.0 - smoothstep(0.20, 1.35, abs(altitude));
    if (weight > 0.001)
    {
        float2 uv = float2(dot(local.xy, float2(-n.y,n.x)) * 0.19, altitude * 0.51);
        uv.y += 0.065 * sin(uv.x * 9.0 + sheet);
        float3 grain = Texture2DSampleLevel(Dust, DustSampler, uv + sheet * 0.37,
            max(0.0, log2(0.32 * length(local - eye)))).rgb;
        float strand = smoothstep(0.38, 0.79, grain.r + 0.46 * (grain.b - 0.5));
        veil += weight * strand * strand;
    }
}
float3 through = exp(-veil * float3(0.70, 0.91, 1.14));
accumRGB = accumRGB * through + float3(0.036, 0.026, 0.027) * (1.0 - through);
trans *= through;
"""


def ensure_astro_volume_master_material(default_atlas_tex, folder="/Game/Voyage/Shared/Materials", spiral=False):
    """构建移动端前向渲染（Vulkan / ES31）共享真三维天体体积光线步进主材质 M_AstroVolume3D_Master。

    使用 BLEND_ALPHA_COMPOSITE (Premultiplied SrcOne + DstInvSrcAlpha) 物理复刻 Blender Cycles
    Beer-Lambert 发射+暗尘吸收方程，通过 LWC 安全的 World->Local TransformPosition 支持 14 亿 cm 超远距坐标与无限缩放飞入星云内部。
    """
    mat, _ = _get_or_create_mat(folder, "M_SpiralVolume" if spiral else "M_AstroVolume3D_Master")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ALPHA_COMPOSITE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)

    # 1. VolumeAtlas TextureObjectParameter
    p_tex = lib.create_material_expression(mat, ue.MaterialExpressionTextureObjectParameter, -900, -320)
    p_tex.set_editor_property("parameter_name", "VolumeAtlas")
    p_tex.set_editor_property("texture", default_atlas_tex)
    p_tex.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    # 2. LWC-safe HitPosLocal = TransformPosition(AbsoluteWorldPosition, WORLD -> LOCAL)
    wp = lib.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -1120, -140)
    tp_hit = lib.create_material_expression(mat, ue.MaterialExpressionTransformPosition, -860, -140)
    tp_hit.set_editor_property("transform_source_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tp_hit.set_editor_property("transform_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    _connect(lib, wp, "", tp_hit, "")

    # 3. LWC-safe CamPosLocal = TransformPosition(CameraPositionWS, WORLD -> LOCAL)
    cp = lib.create_material_expression(mat, ue.MaterialExpressionCameraPositionWS, -1120, -20)
    tp_cam = lib.create_material_expression(mat, ue.MaterialExpressionTransformPosition, -860, -20)
    tp_cam.set_editor_property("transform_source_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tp_cam.set_editor_property("transform_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    _connect(lib, cp, "", tp_cam, "")

    # 4. BoxSizeMeters (RGB), AbsorptionTint (RGB), VolumeParamsA (RGBA: EmScale, DenScale, Steps, AxisMode)
    p_box = lib.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -900, 120)
    p_box.set_editor_property("parameter_name", "BoxSizeMeters")
    p_box.set_editor_property("default_value", ue.LinearColor(13.08, 12.84, 11.52, 1.0))

    p_abs = lib.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -900, 280)
    p_abs.set_editor_property("parameter_name", "AbsorptionTint")
    p_abs.set_editor_property("default_value", ue.LinearColor(1.0, 1.0, 1.0, 1.0))

    p_pa = lib.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -1120, 440)
    p_pa.set_editor_property("parameter_name", "VolumeParamsA")
    p_pa.set_editor_property("default_value", ue.LinearColor(1.0, 1.0, 64.0, 0.0))
    pa_append = lib.create_material_expression(mat, ue.MaterialExpressionAppendVector, -860, 440)
    _connect(lib, p_pa, "", pa_append, "A")
    _connect(lib, p_pa, "A", pa_append, "B")

    # 5. Pixel coordinates for IGN jitter = ScreenPosition.PixelPosition (output pin 1)
    sp = lib.create_material_expression(mat, ue.MaterialExpressionScreenPosition, -900, 600)

    # 6. Custom HLSL Beer-Lambert Raymarcher
    custom = lib.create_material_expression(mat, ue.MaterialExpressionCustom, -420, 80)
    code = _ASTRO_VOL3D_HLSL
    names = ["VolAtlas", "HitPosLocal", "CamPosLocal", "BoxSize", "AbsTint", "ParamsA", "ScreenPos"]
    from volume_structure import add_structure, strands
    dust = add_structure(lib, mat)
    detail = _SPIRAL_DUST if spiral else strands("ro", "rd", "BoxSize", "tStart", "tFar", "accumRGB")
    if not spiral:
        # 跨越体积时按盒内光程取连续步长，防止不同角度的取样突然成排错位。
        code = code.replace("float dtLocal = (tFar - tStart) / numSteps;", """
float rate = lerp(max(numSteps, 84.0),numSteps,smoothstep(0.52,1.35,length(ro)));
float dtLocal = min(tFar - tStart, 1.0/rate);
numSteps = floor((tFar-tStart)/dtLocal + 0.5);
""")
    code = code.replace("float avgTrans =", detail + "\nfloat avgTrans =")
    names.append("Dust")
    custom.set_editor_property("code", code)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "AstroVolume3D_Raymarch")

    inputs = []
    for nm in names:
        ci = ue.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)

    _connect(lib, p_tex, "", custom, "VolAtlas")
    _connect(lib, tp_hit, "", custom, "HitPosLocal")
    _connect(lib, tp_cam, "", custom, "CamPosLocal")
    _connect(lib, p_box, "", custom, "BoxSize")
    _connect(lib, p_abs, "", custom, "AbsTint")
    _connect(lib, pa_append, "", custom, "ParamsA")
    _connect(lib, sp, "PixelPosition", custom, "ScreenPos")
    _connect(lib, dust, "", custom, "Dust")

    # Split RGBA -> RGB to EmissiveColor, A to Opacity
    mask_rgb = lib.create_material_expression(mat, ue.MaterialExpressionComponentMask, -120, 20)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    _connect(lib, custom, "", mask_rgb, "")
    _connect_prop(lib, mask_rgb, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    mask_a = lib.create_material_expression(mat, ue.MaterialExpressionComponentMask, -120, 180)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    _connect(lib, custom, "", mask_a, "")
    _connect_prop(lib, mask_a, "", ue.MaterialProperty.MP_OPACITY)

    lib.recompile_material(mat)
    REGISTRY.save_loaded_asset(mat, False)
    return mat


def ensure_astro_volume_instance(master_mat, folder: str, mi_name: str, atlas_tex, spec: dict):
    """为单个星云/星系创建共享主材质的 MaterialInstanceConstant（零着色器变体膨胀）。"""
    REGISTRY.make_directory(folder)
    mi_path = f"{folder}/{mi_name}"
    mi = REGISTRY.load_asset(mi_path) if REGISTRY.does_asset_exist(mi_path) else None
    if mi is None:
        mi = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew()
        )
    lib = ue.MaterialEditingLibrary
    lib.set_material_instance_parent(mi, master_mat)
    lib.set_material_instance_texture_parameter_value(mi, "VolumeAtlas", atlas_tex)

    bx, by, bz = spec["box_size_m"]
    lib.set_material_instance_vector_parameter_value(mi, "BoxSizeMeters", ue.LinearColor(bx, by, bz, 1.0))

    at = spec.get("absorption_tint", [1.0, 1.0, 1.0])
    lib.set_material_instance_vector_parameter_value(mi, "AbsorptionTint", ue.LinearColor(at[0], at[1], at[2], 1.0))

    em_scale = float(spec["e_max"]) * float(spec.get("emission_gain", 1.0))
    den_scale = float(spec["s_max"]) * float(spec.get("density_gain", 1.0))
    steps = float(spec.get("step_count", 64.0))
    axis_mode = float(spec.get("axis_mode", 0.0))
    lib.set_material_instance_vector_parameter_value(
        mi, "VolumeParamsA", ue.LinearColor(em_scale, den_scale, steps, axis_mode)
    )
    lib.update_material_instance(mi)
    REGISTRY.save_loaded_asset(mi, False)
    return mi
