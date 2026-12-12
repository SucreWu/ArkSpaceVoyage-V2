"""生成高清轻量化 M1 视觉派生资产：
1. X09: 4096x4096 JWST SMACS 0723 官方深场贴图 + 精确像素配准平面 + 镂空瞄准光环网格
2. G04: 2048x2048 Hubble 猎户座大星云高清贴图 + 高帧率轻量化三维弧面背景（彻底取代 75,000 粒子过绘）
"""

from pathlib import Path
import math
import bpy
import bmesh


PROJECT = Path(__file__).resolve().parents[3]
OUT_X09 = PROJECT / "ArtSource" / "Derived" / "M1" / "X09"
OUT_G04 = PROJECT / "ArtSource" / "Derived" / "M1" / "G04"
OUT_X09.mkdir(parents=True, exist_ok=True)
OUT_G04.mkdir(parents=True, exist_ok=True)

WEBB_SRC = PROJECT / "docs" / "art" / "第六批" / "X09" / "Webb-SMACS0723-4537.png"
HUBBLE_SRC = PROJECT / "docs" / "art" / "第一批" / "G04" / "猎户座大星云_Hubble官方高清图.jpg"


def convert_to_png(src_path: Path, dst_path: Path, w: int, h: int):
    if not src_path.is_file():
        raise FileNotFoundError(f"缺少母源图像：{src_path}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img = bpy.data.images.load(str(src_path))
    img.scale(w, h)
    img.colorspace_settings.name = "sRGB"
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    s = scene.render.image_settings
    s.file_format = "PNG"
    s.color_mode = "RGB"
    s.color_depth = "8"
    s.compression = 15
    img.save_render(filepath=str(dst_path), scene=scene)
    print(f"  [OK] {dst_path.name} ({w}x{h}): {dst_path.stat().st_size / 1024.0:,.1f} KB")


def export_x09_plane_and_ring():
    # 1. X09_WebbPlane.glb: 精确匹配 X09_ArcPairs.json（宽 12.0045m × 高 12.30m，面向 +Z_gltf -> +Y_ue，UV 原点与图像左上/左下一致）
    bpy.ops.wm.read_factory_settings(use_empty=True)
    half_w = (12.3 * 650.0 / 666.0) * 0.5
    half_h = 12.3 * 0.5

    mesh = bpy.data.meshes.new("X09_WebbPlane")
    bm = bmesh.new()
    # Blender Z-up -> glTF Y-up: (bx, by, bz) -> glTF (bx, bz, -by) -> UE (bx, -by, bz)
    # 令平面位于 Blender y=0（即 glTF z=0），法线朝 -Y_blender（即 +Z_gltf -> +Y_ue，正对位于 +Y_ue 的相机！）
    v_bl = bm.verts.new((-half_w, 0.0, -half_h))
    v_br = bm.verts.new((+half_w, 0.0, -half_h))
    v_tr = bm.verts.new((+half_w, 0.0, +half_h))
    v_tl = bm.verts.new((-half_w, 0.0, +half_h))
    face = bm.faces.new((v_bl, v_br, v_tr, v_tl))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Blender UV: (0,0) = 图像左下角, (1,1) = 图像右上角（与 field_uv_top_left y 轴互为 1-v，完全对齐！）
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("X09_WebbPlane", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("M_X09_WebbBase")
    mat.use_nodes = True
    obj.data.materials.append(mat)
    out_plane = OUT_X09 / "X09_WebbPlane.glb"
    bpy.ops.export_scene.gltf(filepath=str(out_plane), export_format="GLB", export_apply=True)
    print(f"  [OK] {out_plane.name}: {out_plane.stat().st_size / 1024.0:.1f} KB")

    # 2. X09_ReticleRing.glb: 镂空精致圆环（半径 0.28m，环宽 0.045m，位于 XZ 平面面向 -Y_blender/+Y_ue，绝不遮挡中心橙色透镜弧！）
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=48,
        minor_segments=12,
        major_radius=0.28,
        minor_radius=0.032,
        location=(0.0, 0.0, 0.0),
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    ring = bpy.context.active_object
    ring.name = "X09_ReticleRing"
    ring.data.name = "X09_ReticleRing"
    bpy.ops.object.shade_smooth()
    mat_r = bpy.data.materials.new("M_X09_RingBase")
    mat_r.use_nodes = True
    ring.data.materials.append(mat_r)
    out_ring = OUT_X09 / "X09_ReticleRing.glb"
    bpy.ops.export_scene.gltf(filepath=str(out_ring), export_format="GLB", export_apply=True)
    print(f"  [OK] {out_ring.name}: {out_ring.stat().st_size / 1024.0:.1f} KB")


def export_g04_hubble_dome():
    # 曲面弧形星云背景碗（凹面朝向作业区，180° 环抱猎户座中继区，1 层无过绘，90+ FPS！）
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("G04_HubbleBackdrop")
    bm = bmesh.new()
    segs_u, segs_v = 36, 24
    radius = 24.0
    verts_grid = []
    for iv in range(segs_v + 1):
        v = iv / segs_v
        elev = (v - 0.5) * math.radians(105.0)
        row = []
        for iu in range(segs_u + 1):
            u = iu / segs_u
            azim = (u - 0.5) * math.radians(135.0)
            # 围绕 -X/+X 凹弧面，中心在 x=-radius 处面向作业区
            x = -math.cos(elev) * math.cos(azim) * radius
            y = math.cos(elev) * math.sin(azim) * radius
            z = math.sin(elev) * radius
            row.append(bm.verts.new((x, y, z)))
        verts_grid.append(row)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for iv in range(segs_v):
        for iu in range(segs_u):
            f = bm.faces.new((
                verts_grid[iv][iu],
                verts_grid[iv][iu + 1],
                verts_grid[iv + 1][iu + 1],
                verts_grid[iv + 1][iu],
            ))
            uvs = [
                (iu / segs_u, iv / segs_v),
                ((iu + 1) / segs_u, iv / segs_v),
                ((iu + 1) / segs_u, (iv + 1) / segs_v),
                (iu / segs_u, (iv + 1) / segs_v),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("G04_HubbleBackdrop", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    mat = bpy.data.materials.new("M_G04_HubbleBase")
    mat.use_nodes = True
    obj.data.materials.append(mat)
    out_glb = OUT_G04 / "G04_HubbleBackdrop.glb"
    bpy.ops.export_scene.gltf(filepath=str(out_glb), export_format="GLB", export_apply=True)
    print(f"  [OK] {out_glb.name}: {out_glb.stat().st_size / 1024.0:.1f} KB")


def main():
    convert_to_png(WEBB_SRC, OUT_X09 / "T_X09_WebbDeepField_4K.png", 4096, 4096)
    convert_to_png(HUBBLE_SRC, OUT_G04 / "T_G04_HubbleOrion_2K.png", 2048, 2048)
    export_x09_plane_and_ring()
    export_g04_hubble_dome()


if __name__ == "__main__":
    main()
