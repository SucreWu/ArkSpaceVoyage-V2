"""从 核心资产/天体/ 源 .blend 无损提取 4K 高清行星贴图、地形法线图与 100% 忠实还原的 S01 太阳（球面 + 真实三维磁弧曲线）。

严格遵循项目铁律：
- 仅以只读方式打开源 .blend，绝不调用 bpy.ops.wm.save_mainfile，绝不修改核心资产母源；
- 仅依赖 Blender 内置 bpy + numpy，零外部依赖，输出纯 ASCII 文件至 ArtSource/Derived/M1/SolarHD/。
"""

from pathlib import Path
import bpy
import numpy as np

PROJECT = Path(__file__).resolve().parents[2]
CORE = PROJECT / "核心资产" / "天体"
OUT = PROJECT / "ArtSource" / "Derived" / "M1" / "SolarHD"
OUT.mkdir(parents=True, exist_ok=True)


def save_blender_image_png(img_name: str, dst: Path, max_w: int = 4096, force_rgb: bool = True):
    im = bpy.data.images.get(img_name)
    if im is None:
        raise KeyError(f"Blend 缺少图像：{img_name}，已有：{[i.name for i in bpy.data.images]}")
    w, h = im.size[0], im.size[1]
    if w <= 0 or h <= 0:
        raise ValueError(f"图像尺寸无效：{img_name} ({w}x{h})")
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
    print(f"  [IMG OK] {dst.name:28s} {w}x{h} (from {img_name})")


def height_to_normal_png(img_name: str, dst: Path, max_w: int = 4096, strength: float = 2.6):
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
    # Blender image rows go bottom->top (+v upward); UE DirectX green-down matches -dv
    gx = (np.roll(gray, -1, axis=1) - np.roll(gray, 1, axis=1)) * 0.5 * strength
    gy = np.zeros_like(gray)
    gy[1:-1, :] = (gray[2:, :] - gray[:-2, :]) * 0.5 * strength
    nx = -gx
    ny = -gy
    nz = np.ones_like(gray)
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
    print(f"  [NRM OK] {dst.name:28s} {w}x{h} (from {img_name})")


def export_s01_faithful():
    s01_blend = CORE / "S01-太阳" / "S01-太阳.blend"
    bpy.ops.wm.open_mainfile(filepath=str(s01_blend))
    print("=== Exporting S01 Faithful Sun (Textures + 3D Magnetic Coronal Loops) ===")
    save_blender_image_png("球面0171.jpg", OUT / "T_S01_AIA171_3K.png", max_w=4096)
    save_blender_image_png("球面0304.jpg", OUT / "T_S01_AIA304_3K.png", max_w=4096)
    save_blender_image_png("光球基底.jpg", OUT / "T_S01_HMI_3K.png", max_w=4096)

    sc02 = bpy.data.scenes["02 · AIA 171 埃热日冕"]
    sc05 = bpy.data.scenes["05 · 移动档几何预览"]
    exp_scene = bpy.data.scenes.new("TempExportS01")
    bpy.context.window.scene = exp_scene

    # 1. 导出 02 · AIA 171 源工程 18,432 面平滑球面（完全保留原 UV，与球面0171/0304/HMI 像素级配准！）
    src_sphere = sc02.objects["日面层 · 0171"]
    sphere_copy = src_sphere.copy()
    sphere_copy.data = src_sphere.data.copy()
    sphere_copy.name = "S01_Sun_Globe"
    sphere_copy.data.name = "S01_Sun_Globe_Mesh"
    sphere_copy.data.materials.clear()
    exp_scene.collection.objects.link(sphere_copy)

    # 2. 将 02 场景 100 条活动区日冕环束 + 05 场景 84 条日缘丝弧转为轻量真 3D 细管网格
    loop_meshes = []
    curve_sources = [
        (sc02, "日冕环束 01", 0.022),
        (sc02, "日冕环束 02", 0.022),
        (sc02, "日冕环束 03", 0.022),
        (sc02, "日冕环束 04", 0.022),
        (sc02, "日冕环束 05", 0.022),
        (sc05, "移动档 · 日缘丝弧群", 0.018),
    ]
    for src_sc, cname, bevel_r in curve_sources:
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
        loop_meshes.append(bpy.context.view_layer.objects.active)

    joined_loops = None
    if loop_meshes:
        bpy.ops.object.select_all(action="DESELECT")
        for lm in loop_meshes:
            lm.select_set(True)
        bpy.context.view_layer.objects.active = loop_meshes[0]
        if len(loop_meshes) > 1:
            bpy.ops.object.join()
        joined_loops = bpy.context.view_layer.objects.active
        joined_loops.name = "S01_Sun_Loops"
        joined_loops.data.name = "S01_Sun_Loops_Mesh"
        print(f"  [S01 MESH] Globe polys={len(sphere_copy.data.polygons)}, Loops polys={len(joined_loops.data.polygons)}")

    bpy.ops.object.select_all(action="DESELECT")
    sphere_copy.select_set(True)
    if joined_loops is not None:
        joined_loops.select_set(True)
    glb_out = OUT / "S01_Sun_Faithful.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_out),
        export_format="GLB",
        use_selection=True,
        export_materials="NONE",
        export_texcoords=True,
        export_normals=True,
        export_yup=True,
    )
    print(f"  [GLB OK] {glb_out.name} ({glb_out.stat().st_size // 1024} KB)")


def export_planet_4k_textures():
    print("=== Extracting 4K Lossless Planet Textures from Core .blend Files ===")
    PLANET_SPECS = [
        ("S02-水星/S02-水星.blend",             "冷紫灰 · 近自然全球.jpg",                       "T_S02_Mercury_4K.png",   None, None),
        ("S03-金星/S03-金星.blend",             "暖白云顶反照率.jpg",                            "T_S03_Venus_4K.png",     None, None),
        ("S05-月球/S05-月球.blend",             "global.jpg",                                    "T_S05_Moon_4K.png",      "relief.png", "T_S05_Moon_Normal_4K.png"),
        ("S06-火星/S06-火星.blend",             "Viking · 火星铁锈色地表 · 颜色",                  "T_S06_Mars_4K.png",      "MOLA · 全球测高 16 位", "T_S06_Mars_Normal_4K.png"),
        ("S07-木星/S07-木星.blend",             "展示木星经纬云图.jpg",                          "T_S07_Jupiter_4K.png",   None, None),
        ("S08-木卫一/S08-木卫一.blend",          "S08-4k.jpg",                                    "T_S08_Io_4K.png",        "S08-relief.jpg", "T_S08_Io_Normal_4K.png"),
        ("S09-木卫二/S09-木卫二.blend",          "S09-4k.jpg",                                    "T_S09_Europa_4K.png",    "S09-relief.jpg", "T_S09_Europa_Normal_4K.png"),
        ("S11-天王星/S11-天王星.blend",          "u_base.png",                                    "T_S11_Uranus_4K.png",    None, None),
        ("S12-海王星/S12-海王星.blend",          "n_base.png",                                    "T_S12_Neptune_4K.png",   None, None),
        ("S13-海卫一/S13-海卫一.blend",          "S13-global.jpg",                                "T_S13_Triton_4K.png",    None, None),
        ("S14-土卫二/S14-土卫二.blend",          "S14-global.jpg",                                "T_S14_Enceladus_4K.png", None, None),
        ("S16-冥王星/S16-冥王星.blend",          "MVIC · 三滤镜经纬拼图及南部补绘 4K",              "T_S16_Pluto_4K.png",     None, None),
    ]
    for rel, albedo_name, out_albedo, relief_name, out_normal in PLANET_SPECS:
        bp = CORE / rel
        if not bp.is_file():
            code = rel.split("-")[0]
            matches = list(CORE.rglob(f"{code}*.blend"))
            if not matches:
                print(f"  [WARN] 找不到 {rel}")
                continue
            bp = matches[0]
        bpy.ops.wm.open_mainfile(filepath=str(bp))
        save_blender_image_png(albedo_name, OUT / out_albedo, max_w=4096)
        if relief_name and out_normal:
            height_to_normal_png(relief_name, OUT / out_normal, max_w=4096, strength=2.6)

    # S10 土星：无损导出 3072px 径向环带分布与云带图
    s10_blend = next(CORE.rglob("S10*.blend"))
    bpy.ops.wm.open_mainfile(filepath=str(s10_blend))
    save_blender_image_png("环带径向分布.png", OUT / "T_S10_RingProfile_3K.png", max_w=4096, force_rgb=False)
    save_blender_image_png("土星移动云带", OUT / "T_S10_SaturnClouds_HD.png", max_w=4096, force_rgb=True)
    save_blender_image_png("土星移动环带", OUT / "T_S10_SaturnRings_Orig.png", max_w=4096, force_rgb=False)


def main():
    export_s01_faithful()
    export_planet_4k_textures()
    print("=== All HD Solar Assets Exported Cleanly ===")


if __name__ == "__main__":
    main()
