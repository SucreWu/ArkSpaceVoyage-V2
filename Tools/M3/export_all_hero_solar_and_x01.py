"""只读从 核心资产/天体/ 全部 16 份太阳系源 .blend + X01 仙女座 .blend 无损导出最高精度三维英雄网格与原生 4K/8K 贴图。

严格遵循项目铁律：
- 仅以只读方式打开源 .blend，绝不修改任何核心资产母源；
- 放开包体限制，彻底弃用低面移动代理，原汁原味保留高面数地形位移（火星 15.7 万面 + 8K Viking + MOLA、月球 10 万面 LOLA、水星 9.7 万面、木星大红斑立体云层、土星 4 万面 + 3K 径向十环、天王星 7.8 万面 + 13 环、海王星 7.5 万面 + 大暗斑立体云、太阳 184+72 条真三维磁弧与日珥）；
- 输出全部纯 ASCII 文件至 ArtSource/Derived/Hero36/。
"""

from pathlib import Path
import bpy
import numpy as np

PROJECT = Path(__file__).resolve().parents[2]
CORE = PROJECT / "核心资产" / "天体"
OUT = PROJECT / "ArtSource" / "Derived" / "Hero36"
OUT.mkdir(parents=True, exist_ok=True)


def find_blend(code: str) -> Path:
    matches = sorted(CORE.rglob(f"{code}*.blend"))
    if not matches:
        raise FileNotFoundError(f"找不到 {code} 源 .blend")
    return matches[0]


def save_image_png(img_name: str, dst: Path, max_w: int = 8192, force_rgb: bool = True):
    im = bpy.data.images.get(img_name)
    if im is None:
        raise KeyError(f"Blend 缺少图像：{img_name}，已有：{[i.name for i in bpy.data.images]}")
    w, h = im.size[0], im.size[1]
    tmp = im.copy()
    if w > max_w:
        nh = max(1, int(round(h * (max_w / float(w)))))
        tmp.scale(max_w, nh)
        w, h = max_w, nh
    if force_rgb:
        px = np.empty(w * h * 4, dtype=np.float32)
        tmp.pixels.foreach_get(px)
        px[3::4] = 1.0
        tmp.pixels.foreach_set(px)
    tmp.filepath_raw = str(dst)
    tmp.file_format = "PNG"
    tmp.save()
    bpy.data.images.remove(tmp)
    print(f"  [IMG] {dst.name:30s} {w}x{h} <- {img_name}")


def height_to_normal_png(img_name: str, dst: Path, max_w: int = 8192, strength: float = 2.6):
    im = bpy.data.images.get(img_name)
    if im is None:
        return
    tmp = im.copy()
    w, h = tmp.size[0], tmp.size[1]
    if w > max_w:
        nh = max(1, int(round(h * (max_w / float(w)))))
        tmp.scale(max_w, nh)
        w, h = max_w, nh
    px = np.empty(w * h * 4, dtype=np.float32)
    tmp.pixels.foreach_get(px)
    bpy.data.images.remove(tmp)

    gray = px.reshape((h, w, 4))[:, :, 0]
    gx = (np.roll(gray, -1, axis=1) - np.roll(gray, 1, axis=1)) * 0.5 * strength
    gy = np.zeros_like(gray)
    gy[1:-1, :] = (gray[2:, :] - gray[:-2, :]) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(gray)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)

    out_px = np.ones((h, w, 4), dtype=np.float32)
    out_px[:, :, 0] = np.clip(nx * inv_len * 0.5 + 0.5, 0.0, 1.0)
    out_px[:, :, 1] = np.clip(ny * inv_len * 0.5 + 0.5, 0.0, 1.0)
    out_px[:, :, 2] = np.clip(nz * inv_len * 0.5 + 0.5, 0.0, 1.0)

    nrm = bpy.data.images.new(name=dst.stem, width=w, height=h, alpha=False)
    nrm.colorspace_settings.name = "Non-Color"
    nrm.pixels.foreach_set(out_px.ravel())
    nrm.filepath_raw = str(dst)
    nrm.file_format = "PNG"
    nrm.save()
    bpy.data.images.remove(nrm)
    print(f"  [NRM] {dst.name:30s} {w}x{h} <- {img_name}")


def export_clean_glb(objs, dst: Path, export_materials="EXPORT", apply_modifiers=True):
    # 清除其他场景的对象选中状态，并只导出当前活动临时场景中的纯 ASCII 英雄网格
    for o in bpy.data.objects:
        try:
            o.select_set(False)
        except Exception:
            pass
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.parent = None
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(dst),
        export_format="GLB",
        use_selection=True,
        use_active_scene=True,
        export_apply=apply_modifiers,
        export_materials=export_materials,
        export_texcoords=True,
        export_normals=True,
        export_yup=True,
    )
    print(f"  [GLB] {dst.name:30s} ({dst.stat().st_size // 1024:6d} KB) objs={len(objs)}")


def convert_curves_to_joined_mesh(exp_scene, curve_specs, out_name: str):
    meshes = []
    for src_sc, cname, bevel_r in curve_specs:
        co = src_sc.objects.get(cname)
        if co is None or co.type != "CURVE":
            continue
        c_copy = co.copy()
        c_copy.data = co.data.copy()
        c_copy.data.bevel_depth = bevel_r
        c_copy.data.bevel_resolution = 1
        c_copy.data.resolution_u = 6
        c_copy.data.materials.clear()
        exp_scene.collection.objects.link(c_copy)
        bpy.ops.object.select_all(action="DESELECT")
        c_copy.select_set(True)
        bpy.context.view_layer.objects.active = c_copy
        bpy.ops.object.convert(target="MESH")
        meshes.append(bpy.context.view_layer.objects.active)
    if not meshes:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = out_name
    joined.data.name = f"{out_name}_Mesh"
    return joined


def export_s01_hero():
    print("=== [S01] Faithful Sun Hero (18K Globe + 184 AIA171 Loops + 72 AIA304 Prominences + Limb LUT) ===")
    bpy.ops.wm.open_mainfile(filepath=str(find_blend("S01")))
    save_image_png("球面0171.jpg", OUT / "T_S01_AIA171_3K.png", max_w=8192)
    save_image_png("球面0304.jpg", OUT / "T_S01_AIA304_3K.png", max_w=8192)
    save_image_png("中心至日缘标尺.png", OUT / "T_S01_LimbLUT.png", max_w=256)

    # 无损合成 HMI 固有对比底图 × NOAA 13664 黑子暗区（保留真实临边暗化交由 UE 材质按视线夹角实时查中心至日缘标尺.png！）
    def get_rgb(name):
        im = bpy.data.images[name]
        w, h = im.size[0], im.size[1]
        px = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        return px.reshape((h, w, 4))[:, :, :3], w, h

    base, w, h = get_rgb("光球基底.jpg")
    spots, _, _ = get_rgb("太阳黑子分区.jpg")
    # 黑子分区中暗核区域比基底更暗，取 min 完美融合 13 处黑子（含 NOAA 13664）
    hmi_base = np.minimum(base, spots)
    out_px = np.ones((h, w, 4), dtype=np.float32)
    out_px[:, :, :3] = np.clip(hmi_base, 0.0, 1.0)
    tmp = bpy.data.images.new(name="T_S01_HMIBase", width=w, height=h, alpha=False)
    tmp.pixels.foreach_set(out_px.ravel())
    tmp.filepath_raw = str(OUT / "T_S01_HMI_Base_3K.png")
    tmp.file_format = "PNG"
    tmp.save()
    bpy.data.images.remove(tmp)
    print(f"  [IMG] T_S01_HMI_Base_3K.png          {w}x{h} <- 光球基底 ∩ 太阳黑子分区")

    sc02 = bpy.data.scenes["02 · AIA 171 埃热日冕"]
    sc03 = bpy.data.scenes["03 · AIA 304 埃色球与过渡区"]
    sc05 = bpy.data.scenes["05 · 移动档几何预览"]
    exp = bpy.data.scenes.new("ExpS01")
    bpy.context.window.scene = exp

    src_sphere = sc02.objects["日面层 · 0171"]
    globe = src_sphere.copy()
    globe.data = src_sphere.data.copy()
    globe.name = "S01_Sun_Globe"
    globe.data.name = "S01_Sun_Globe_Mesh"
    globe.data.materials.clear()
    exp.collection.objects.link(globe)

    loops_171 = convert_curves_to_joined_mesh(exp, [
        (sc02, "日冕环束 01", 0.022),
        (sc02, "日冕环束 02", 0.022),
        (sc02, "日冕环束 03", 0.022),
        (sc02, "日冕环束 04", 0.022),
        (sc02, "日冕环束 05", 0.022),
        (sc05, "移动档 · 日缘丝弧群", 0.018),
    ], "S01_Sun_Loops171")

    loops_304 = convert_curves_to_joined_mesh(exp, [
        (sc03, "日珥弧母型 01", 0.024),
        (sc03, "日珥弧母型 02", 0.024),
        (sc03, "日珥弧母型 03", 0.024),
    ], "S01_Sun_Loops304")

    objs = [o for o in (globe, loops_171, loops_304) if o is not None]
    export_clean_glb(objs, OUT / "S01_Sun_Hero.glb", export_materials="NONE", apply_modifiers=True)


def export_s04_earth_hero():
    print("=== [S04] Faithful Earth Hero (40K Globe + 40K MODIS Clouds + Full 5400x2700 Native Textures) ===")
    bpy.ops.wm.open_mainfile(filepath=str(find_blend("S04")))
    save_image_png("surface.jpg", OUT / "T_S04_Earth_Albedo_5K.png", max_w=8192, force_rgb=True)
    save_image_png("global-mask.png", OUT / "T_S04_Earth_OceanMask_5K.png", max_w=8192, force_rgb=True)
    save_image_png("cloud.jpg", OUT / "T_S04_Earth_Clouds_2K.png", max_w=8192, force_rgb=True)

    sc01 = bpy.data.scenes["01 · 地球全球绕行"]
    exp = bpy.data.scenes.new("ExpS04")
    bpy.context.window.scene = exp

    objs = []
    for src_name, new_name in (("01 地表 · 2004 五月 BMNG", "S04_Earth_Globe"), ("03 云盖 · 独立海拔", "S04_Earth_Clouds")):
        src = sc01.objects.get(src_name)
        if src is None:
            continue
        cp = src.copy()
        cp.data = src.data.copy()
        cp.name = new_name
        cp.data.name = f"{new_name}_Mesh"
        cp.data.materials.clear()
        exp.collection.objects.link(cp)
        objs.append(cp)
    export_clean_glb(objs, OUT / "S04_Earth_Hero.glb", export_materials="NONE", apply_modifiers=True)


def export_s10_saturn_hero():
    print("=== [S10] Faithful Saturn Hero (32K Oblate Globe + 10 High-Res Ring Bands + 3072px Ring Profile) ===")
    bpy.ops.wm.open_mainfile(filepath=str(find_blend("S10")))
    save_image_png("云带底色.png", OUT / "T_S10_Saturn_Albedo.png", max_w=8192, force_rgb=True)
    save_image_png("环带径向分布.png", OUT / "T_S10_RingProfile_3K.png", max_w=8192, force_rgb=False)
    save_image_png("行星投影.png", OUT / "T_S10_RingShadow.png", max_w=8192, force_rgb=True)

    sc01 = bpy.data.scenes[0]
    exp = bpy.data.scenes.new("ExpS10")
    bpy.context.window.scene = exp

    objs = []
    ring_idx = 0
    for o in sc01.objects:
        if o.type != "MESH":
            continue
        cp = o.copy()
        cp.data = o.data.copy()
        cp.data.materials.clear()
        if "土星" in o.name:
            cp.name = "S10_Saturn_Globe"
            cp.data.name = "S10_Saturn_Globe_Mesh"
            objs.insert(0, cp)
        else:
            # 去掉 SOLIDIFY 避免透明薄环双层叠加自遮挡，保留双面渲染最锐利
            cp.modifiers.clear()
            cp.name = f"S10_Saturn_Ring{ring_idx:02d}"
            cp.data.name = f"S10_Saturn_Ring{ring_idx:02d}_Mesh"
            ring_idx += 1
            objs.append(cp)
        exp.collection.objects.link(cp)
    export_clean_glb(objs, OUT / "S10_Saturn_Hero.glb", export_materials="NONE", apply_modifiers=True)


def export_hero_planet(code: str, name: str, scene_idx: int, albedo_img: str, relief_img: str = None, keep_all_meshes_with_mats: bool = False):
    print(f"=== [{code}] Exporting Blender Hero Scene -> {code}_{name}_Hero ===")
    bpy.ops.wm.open_mainfile(filepath=str(find_blend(code)))
    if albedo_img:
        save_image_png(albedo_img, OUT / f"T_{code}_{name}_Hero.png", max_w=8192, force_rgb=True)
    if relief_img:
        height_to_normal_png(relief_img, OUT / f"T_{code}_{name}_Normal.png", max_w=8192, strength=2.6)

    sc = bpy.data.scenes[scene_idx]
    exp = bpy.data.scenes.new(f"Exp_{code}")
    bpy.context.window.scene = exp

    # 清洗为纯 ASCII 对象/材质/贴图名，直接原样导出 Blender 英雄高模（含立体大红斑/大暗斑/13 环/真实地形位移！）
    src_meshes = [o for o in sc.objects if o.type == "MESH"]
    # 确保球面主网格排第 0 位
    src_meshes.sort(key=lambda o: -len(o.data.polygons))
    objs = []
    for idx, o in enumerate(src_meshes):
        # 跳过纯外层人工大气壳/散射壳（若不需要带原材质多层导出，则只导出主球体防止无材质外球体遮挡本体！）
        if "大气" in o.name or "Atmosphere" in o.name:
            continue
        if not keep_all_meshes_with_mats and len(objs) >= 1:
            continue
        cp = o.copy()
        cp.data = o.data.copy()
        cp.parent = None
        cp.matrix_world = o.matrix_world.copy()
        cp.name = f"{code}_{name}_Part{len(objs):02d}"
        cp.data.name = f"{code}_{name}_Mesh{len(objs):02d}"
        if not keep_all_meshes_with_mats:
            cp.data.materials.clear()
        exp.collection.objects.link(cp)
        objs.append(cp)

    if keep_all_meshes_with_mats:
        for m_idx, mat in enumerate(bpy.data.materials):
            mat.name = f"M_{code}_{name}_{m_idx:02d}"
        for i_idx, im in enumerate(bpy.data.images):
            im.name = f"T_{code}_{name}_Emb{i_idx:02d}"
        export_clean_glb(objs, OUT / f"{code}_{name}_Hero.glb", export_materials="EXPORT", apply_modifiers=True)
    else:
        export_clean_glb(objs, OUT / f"{code}_{name}_Hero.glb", export_materials="NONE", apply_modifiers=True)


def export_x01_andromeda_hero():
    print("=== [X01] Exporting Faithful 3D Andromeda M31 (60K Game Mesh Scene) ===")
    bpy.ops.wm.open_mainfile(filepath=str(find_blend("X01")))
    sc = bpy.data.scenes["移动档 · 游戏网格预览"]
    exp = bpy.data.scenes.new("ExpX01")
    bpy.context.window.scene = exp

    # 将 X01 的 Emission+Transparent 节点转换为 glTF 2.0 标准 KHR_materials_unlit + BLEND 以便 UE 5.8 原样无损呈现！
    mat_map = {}
    for m_idx, mat in enumerate(bpy.data.materials):
        if not mat.use_nodes:
            continue
        # 检查是否由当前场景使用
        tex_img = None
        em_col = (1.0, 0.92, 0.78, 1.0)
        alpha_val = 0.35
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None:
                tex_img = n.image
            elif n.type == "EMISSION":
                em_col = tuple(n.inputs[0].default_value)
            elif n.type == "MIX_SHADER":
                if not n.inputs[0].is_linked:
                    alpha_val = float(n.inputs[0].default_value)

        new_mat = bpy.data.materials.new(name=f"M_X01_Andromeda_{m_idx:02d}")
        new_mat.use_nodes = True
        new_mat.blend_method = "BLEND"
        nt = new_mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 1.0
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 1.35
        if tex_img is not None:
            tex_img.name = f"T_X01_Andromeda_{m_idx:02d}"
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = tex_img
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Emission Color"])
            nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
        else:
            bsdf.inputs["Base Color"].default_value = em_col
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Alpha"].default_value = min(0.42, max(0.08, alpha_val))
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
        mat_map[mat.name] = new_mat

    objs = []
    for idx, o in enumerate(sc.objects):
        if o.type != "MESH":
            continue
        cp = o.copy()
        cp.data = o.data.copy()
        cp.name = f"X01_Andromeda_Part{idx:02d}"
        cp.data.name = f"X01_Andromeda_Mesh{idx:02d}"
        for si, m in enumerate(cp.data.materials):
            if m and m.name in mat_map:
                cp.data.materials[si] = mat_map[m.name]
        exp.collection.objects.link(cp)
        objs.append(cp)

    export_clean_glb(objs, OUT / "X01_Andromeda.glb", export_materials="EXPORT", apply_modifiers=True)


def main():
    export_s01_hero()
    export_s04_earth_hero()
    export_s10_saturn_hero()

    # 其余 13 颗太阳系天体：全部直接导出 Blender 00/01 英雄高模（3.2万～15.7万面真地形）+ 原生 4K/8K 贴图
    export_hero_planet("S02", "Mercury",   0, "冷紫灰 · 近自然全球.jpg",                       None, False)
    export_hero_planet("S03", "Venus",     0, "暖白云顶反照率.jpg",                            None, False)
    export_hero_planet("S05", "Moon",      0, "global.jpg",                                    "relief.png", False)
    export_hero_planet("S06", "Mars",      0, "Viking · 火星铁锈色地表 · 颜色",                  "MOLA · 全球测高 16 位", False)
    export_hero_planet("S07", "Jupiter",   0, "展示木星经纬云图.jpg",                          None, True)
    export_hero_planet("S08", "Io",        0, "S08-4k.jpg",                                    "S08-relief.jpg", False)
    export_hero_planet("S09", "Europa",    0, "S09-4k.jpg",                                    "S09-relief.jpg", False)
    export_hero_planet("S11", "Uranus",    0, "u_base.png",                                    None, True)
    export_hero_planet("S12", "Neptune",   0, "n_base.png",                                    None, True)
    export_hero_planet("S13", "Triton",    0, "S13-global.jpg",                                None, False)
    export_hero_planet("S14", "Enceladus", 0, "S14-global.jpg",                                None, False)
    export_hero_planet("S15", "Titan",     0, "土卫六雾霾盘 · Cassini 可见光参考重建",            None, False)
    export_hero_planet("S16", "Pluto",     0, "MVIC · 三滤镜经纬拼图及南部补绘 4K",              None, False)

    export_x01_andromeda_hero()
    print("=== ALL SOLAR HERO & X01 ANDROMEDA EXPORTS SUCCEEDED ===")


if __name__ == "__main__":
    main()
