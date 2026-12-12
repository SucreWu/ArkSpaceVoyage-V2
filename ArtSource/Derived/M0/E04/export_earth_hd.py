"""从只读源资产 S04-地球.blend 无损提取 4K 级地表/海洋镜面/MODIS 云层贴图，并重建高分段平滑 E06_Earth.glb。

严格不修改原始 .blend 文件，所有派生文件输出到 ArtSource/Derived/M0/ 下。
"""

from pathlib import Path
import math
import bpy


PROJECT = Path(__file__).resolve().parents[4]
SOURCE_BLEND = PROJECT / "核心资产" / "天体" / "S04-地球" / "S04-地球.blend"
OUT_E04 = PROJECT / "ArtSource" / "Derived" / "M0" / "E04" / "EarthHD"
OUT_E06_GLB = PROJECT / "ArtSource" / "Derived" / "M0" / "E06" / "E06_Earth.glb"

OUT_E04.mkdir(parents=True, exist_ok=True)


def save_resized_png(image, target_w, target_h, out_path, color_mode="RGBA"):
    copy = image.copy()
    try:
        if tuple(copy.size) != (target_w, target_h):
            copy.scale(target_w, target_h)
        scene = bpy.context.scene
        settings = scene.render.image_settings
        settings.file_format = "PNG"
        settings.color_mode = color_mode
        settings.color_depth = "8"
        settings.compression = 15
        copy.save_render(filepath=str(out_path), scene=scene)
    finally:
        bpy.data.images.remove(copy)


def save_raw_pixels_png(image, target_w, target_h, out_path, is_data=False):
    """用 Standard 无色调映射管线真正导出无损 PNG（89 50 4E 47），杜绝 Blender 沿用源 JPG 编码或 AgX 压灰。"""
    copy = image.copy()
    scene = bpy.context.scene
    old_vt = scene.view_settings.view_transform
    old_look = scene.view_settings.look
    old_exp = scene.view_settings.exposure
    old_gamma = scene.view_settings.gamma
    try:
        if tuple(copy.size) != (target_w, target_h):
            copy.scale(target_w, target_h)
        copy.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        scene.view_settings.view_transform = "Raw" if is_data else "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0
        settings = scene.render.image_settings
        settings.file_format = "PNG"
        settings.color_mode = "RGB" if not is_data else "BW"
        settings.color_depth = "8"
        settings.compression = 15
        copy.save_render(filepath=str(out_path), scene=scene)
    finally:
        scene.view_settings.view_transform = old_vt
        scene.view_settings.look = old_look
        scene.view_settings.exposure = old_exp
        scene.view_settings.gamma = old_gamma
        bpy.data.images.remove(copy)


def main():
    if not SOURCE_BLEND.is_file():
        raise FileNotFoundError(f"缺少地球源工程：{SOURCE_BLEND}")

    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))

    surf_img = bpy.data.images.get("surface.jpg")
    mask_img = bpy.data.images.get("global-mask.png")
    cloud_img = bpy.data.images.get("cloud.jpg")
    if not (surf_img and mask_img and cloud_img):
        raise RuntimeError(
            f"S04-地球.blend 缺少关键贴图：surface={bool(surf_img)}, mask={bool(mask_img)}, cloud={bool(cloud_img)}"
        )

    albedo_4k = OUT_E04 / "T_Earth_Albedo_4K.png"
    ocean_4k = OUT_E04 / "T_Earth_OceanMask_4K.png"
    clouds_2k = OUT_E04 / "T_Earth_Clouds_2K.png"
    albedo_2k = OUT_E04 / "T_Earth_Albedo_2K.png"

    print(f"Extracting surface.jpg {tuple(surf_img.size)} -> 4096x2048 PNG ...")
    save_raw_pixels_png(surf_img, 4096, 2048, albedo_4k, is_data=False)

    print(f"Extracting global-mask.png {tuple(mask_img.size)} -> 4096x2048 PNG ...")
    save_raw_pixels_png(mask_img, 4096, 2048, ocean_4k, is_data=True)

    print(f"Extracting cloud.jpg {tuple(cloud_img.size)} -> 2048x1024 PNG ...")
    save_raw_pixels_png(cloud_img, 2048, 1024, clouds_2k, is_data=False)

    # 同时保存一份 2048x1024 给 E06_Earth.glb 嵌入（替代旧 1024x512 JPEG，清晰度提升 4 倍且保持轻量化）
    save_raw_pixels_png(surf_img, 2048, 1024, albedo_2k, is_data=False)

    # 重建全新干净场景导出 128x64 高精度平滑单位球（半径 1.0m，保持 E06 33 点盘边角径完全兼容）
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=128,
        ring_count=64,
        radius=1.0,
        calc_uvs=True,
        location=(0.0, 0.0, 0.0),
    )
    sphere = bpy.context.active_object
    sphere.name = "E06_Earth"
    sphere.data.name = "E06_Earth"
    bpy.ops.object.shade_smooth()

    mat = bpy.data.materials.new(name="M_E06_Earth")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    loaded = bpy.data.images.load(str(albedo_2k))
    loaded.name = "T_E06_EarthAlbedo"
    loaded.pack()
    tex_node.image = loaded

    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    sphere.data.materials.append(mat)

    bpy.ops.export_scene.gltf(
        filepath=str(OUT_E06_GLB),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )

    for p in (albedo_4k, ocean_4k, clouds_2k, OUT_E06_GLB):
        size_kb = p.stat().st_size / 1024.0
        print(f"  [OK] {p.name}: {size_kb:,.1f} KB")
    # 清理临时 2K 副本（已内嵌到 E06_Earth.glb）
    if albedo_2k.is_file():
        albedo_2k.unlink()


if __name__ == "__main__":
    main()
