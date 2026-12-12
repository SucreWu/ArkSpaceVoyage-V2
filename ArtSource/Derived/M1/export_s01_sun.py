"""从只读源资产 S01-太阳.blend 无损提取 4K 太阳光球与 SDO AIA 171 日冕贴图，并导出半径 10m 的平滑 S01_Sun.glb。"""

from pathlib import Path
import bpy


PROJECT = Path(__file__).resolve().parents[3]
SOURCE_BLEND = PROJECT / "核心资产" / "天体" / "S01-太阳" / "S01-太阳.blend"
OUT_DIR = PROJECT / "ArtSource" / "Derived" / "M1" / "Solar"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def save_png_standard(image, w, h, out_path):
    copy = image.copy()
    scene = bpy.context.scene
    old_vt = scene.view_settings.view_transform
    old_look = scene.view_settings.look
    old_exp = scene.view_settings.exposure
    old_gamma = scene.view_settings.gamma
    try:
        if tuple(copy.size) != (w, h):
            copy.scale(w, h)
        copy.colorspace_settings.name = "sRGB"
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0
        settings = scene.render.image_settings
        settings.file_format = "PNG"
        settings.color_mode = "RGB"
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
        raise FileNotFoundError(f"缺少太阳源工程：{SOURCE_BLEND}")
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))

    photo_img = bpy.data.images.get("光球基底.jpg")
    euv171_img = bpy.data.images.get("球面0171.jpg")
    if not (photo_img and euv171_img):
        raise RuntimeError(f"S01-太阳.blend 缺少关键贴图：photo={bool(photo_img)}, 171={bool(euv171_img)}")

    out_photo = OUT_DIR / "T_S01_Photosphere_4K.png"
    out_171 = OUT_DIR / "T_S01_Corona171_4K.png"
    out_glb = OUT_DIR / "S01_Sun.glb"

    # 3072x1536 原图高质量导出为 2048x1024 / 3072x1536 -> 规整为 2048x1024 或 4096x2048 2的幂贴图（用 4096x2048 保留全部 3072 原始细节）
    save_png_standard(photo_img, 4096, 2048, out_photo)
    save_png_standard(euv171_img, 4096, 2048, out_171)

    # 导出 128x64 平滑太阳球体（半径 10.0m，与 S02~S16 移动档 20m 直径标准完全统一）
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=10.0, calc_uvs=True, location=(0, 0, 0))
    sphere = bpy.context.active_object
    sphere.name = "S01_Sun"
    sphere.data.name = "S01_Sun"
    bpy.ops.object.shade_smooth()

    mat = bpy.data.materials.new(name="M_S01_SunBase")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 1.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    sphere.data.materials.append(mat)

    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
    )
    for p in (out_photo, out_171, out_glb):
        print(f"  [OK] {p.name}: {p.stat().st_size / 1024.0:,.1f} KB")


if __name__ == "__main__":
    main()
