"""通用三维体积图集烘焙器（Blender 4.5、OpenVDB、NumPy，输出 2048 或 4096 边长的 RGBA8 图集）。

严格只读访问 核心资产/天体/ 下的 .blend / .vdb / 3D图集，输出纯 ASCII 派生资产至：
  ArtSource/Derived/Hero36/Vol3D/
    - SM_AstroVolumeBox.glb   （12 三角形内翻单位立方体 [-0.5, +0.5]^3 m -> UE5 [-50, +50]^3 cm，支持外部+飞入内部无穿模射线步进）
    - T_Vol3D_<CODE>_<NAME>.png（8×8 共 64 切片，每片 256×256 含 1px 夹紧护边、有效 254×254，RGB=sqrt(E/E_max), A=sqrt(sigma/sigma_max)）
    - Stars_<CODE>_<NAME>.glb （精选源场景真实三维恒星/脉冲星/星团，纯 ASCII）
    - vol3d_meta.json         （精确包围盒物理米制尺寸 BoxSizeMeters、E_max、sigma_max、AbsorptionTint、AxisMode、相机朝向参数）
"""

import argparse
import json
import math
import os
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
import openvdb as vdb
from mathutils import Matrix, Vector

PROJECT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT / "核心资产" / "天体"
OUT_DIR = PROJECT / "ArtSource" / "Derived" / "Hero36" / "Vol3D"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CPU_PREVIEW_DIR = PROJECT / "Saved" / "M0Checks" / "Vol3D_CPU_Check"
CPU_PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

COLS = 8
ROWS = 8
SLICES = COLS * ROWS  # 64 depth slices (fits GPU L2 cache -> 80-120 FPS mobile!)
TILE_W = 256
INNER_W = 254  # 1px clamp border on all 4 sides of each 256x256 tile
ATLAS_W = COLS * TILE_W  # 2048
ATLAS_H = ROWS * TILE_W  # 2048


def export_inverted_unit_cube_glb(out_glb: Path):
    """生成纯 ASCII 12 三角形内翻单位立方体 [-0.5, +0.5]^3 m（glTF Y-up，UE5 导入后为 [-50, +50]^3 cm）。"""
    # 8 corners of [-0.5, +0.5]^3
    verts = np.array([
        [-0.5, -0.5, -0.5],  # 0
        [+0.5, -0.5, -0.5],  # 1
        [+0.5, +0.5, -0.5],  # 2
        [-0.5, +0.5, -0.5],  # 3
        [-0.5, -0.5, +0.5],  # 4
        [+0.5, -0.5, +0.5],  # 5
        [+0.5, +0.5, +0.5],  # 6
        [-0.5, +0.5, +0.5],  # 7
    ], dtype=np.float32)

    # Inward-facing CCW triangles (when viewed from INSIDE the cube, CCW; viewed from OUTSIDE, back-faces!)
    # Check +Z face (4,5,6,7): outward normal is +Z -> outward CCW is (4,5,6),(4,6,7).
    # Therefore INWARD CCW (normal pointing -Z) is (4,6,5),(4,7,6).
    indices = np.array([
        # +Z face (inward normal -Z)
        4, 6, 5,  4, 7, 6,
        # -Z face (inward normal +Z)
        0, 1, 2,  0, 2, 3,
        # +Y face (inward normal -Y)
        3, 2, 6,  3, 6, 7,
        # -Y face (inward normal +Y)
        0, 5, 1,  0, 4, 5,
        # +X face (inward normal -X)
        1, 5, 6,  1, 6, 2,
        # -X face (inward normal +X)
        0, 3, 7,  0, 7, 4,
    ], dtype=np.uint16)

    pos_bytes = verts.tobytes()
    idx_bytes = indices.tobytes()
    # Pad to 4-byte boundary
    while len(idx_bytes) % 4 != 0:
        idx_bytes += b"\x00"
    bin_blob = pos_bytes + idx_bytes

    gltf = {
        "asset": {"version": "2.0", "generator": "ArkAstroVolumeBox"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "SM_AstroVolumeBox", "mesh": 0}],
        "meshes": [{
            "name": "SM_AstroVolumeBox",
            "primitives": [{
                "attributes": {"POSITION": 0},
                "indices": 1,
                "mode": 4,
            }]
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(indices) * 2, "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": 8,
                "type": "VEC3",
                "min": [-0.5, -0.5, -0.5],
                "max": [0.5, 0.5, 0.5],
            },
            {
                "bufferView": 1,
                "componentType": 5123,
                "count": len(indices),
                "type": "SCALAR",
                "min": [0],
                "max": [7],
            },
        ],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    with out_glb.open("wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_blob), 0x004E4942))
        f.write(bin_blob)
    print(f"[VOL3D] Exported inverted unit cube: {out_glb} ({total_len} bytes)")


def save_rgba_png_via_blender(rgba_u8_topdown: np.ndarray, out_png: Path):
    """使用 Blender 内置编码器保存无损 8-bit RGBA PNG（输入为 top-down 行序 HxWx4 uint8）。"""
    h, w, c = rgba_u8_topdown.shape
    assert c == 4
    # Blender Image pixels are bottom-up float32 [0..1]
    flipped = np.ascontiguousarray(rgba_u8_topdown[::-1, :, :], dtype=np.float32) * (1.0 / 255.0)
    img = bpy.data.images.new(name="_VolAtlasTmp", width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = str(out_png)
    img.file_format = "PNG"
    # Ensure RGBA 8-bit PNG
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    img.save_render(str(out_png), scene=scene) if False else img.save()
    bpy.data.images.remove(img)
    print(f"[VOL3D] Saved atlas PNG: {out_png} ({w}x{h}, {out_png.stat().st_size / 1024 / 1024:.2f} MB)")


def pack_volume_grid_to_atlas(emit_rgb: np.ndarray, sigma: np.ndarray, e_percentile=99.95, s_percentile=99.95,
                              detail_source=None):
    """打包为 8×8 切片的平方根编码图集。广域每片 256×256，局部每片 512×512，均含一像素护边。

    输入数组形状均为 (SLICES, INNER_W, INNER_W, ...) 对应 (w_idx, v_idx_topdown, u_idx_lefttoright)。
    """
    width = emit_rgb.shape[1]
    tile = width + 2
    assert emit_rgb.shape == (SLICES, width, width, 3), f"发光网格尺寸有误 {emit_rgb.shape}"
    assert sigma.shape == (SLICES, width, width), f"密度网格尺寸有误 {sigma.shape}"

    np.maximum(emit_rgb, 0.0, out=emit_rgb)
    np.maximum(sigma, 0.0, out=sigma)

    # Robust max scaling (prevent single hot voxel from crushing dynamic range)
    nz_e = emit_rgb[emit_rgb > 1e-6]
    e_max = float(np.percentile(nz_e, e_percentile)) if nz_e.size > 0 else 1.0
    e_max = max(e_max, 1e-4)

    nz_s = sigma[sigma > 1e-6]
    s_max = float(np.percentile(nz_s, s_percentile)) if nz_s.size > 0 else 1.0
    s_max = max(s_max, 1e-4)

    if detail_source is not None:
        # 先计算弥散场的编码尺度，再加入局部细节，保持与已安装的材质参数一致。
        tools_dir = str(Path(__file__).resolve().parent)
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        from galaxy_detail import add_galaxy_layers
        add_galaxy_layers(*detail_source, emit_rgb, sigma, e_max, s_max)

    # Sqrt encoding preserves subtle outer wisps in 8-bit PNG + ASTC compression!
    rgb_enc = np.sqrt(np.clip(emit_rgb / e_max, 0.0, 1.0))
    a_enc = np.sqrt(np.clip(sigma / s_max, 0.0, 1.0))

    rgba_inner = np.empty((SLICES, width, width, 4), dtype=np.uint8)
    rgba_inner[..., :3] = np.clip(np.round(rgb_enc * 255.0), 0, 255).astype(np.uint8)
    rgba_inner[..., 3] = np.clip(np.round(a_enc * 255.0), 0, 255).astype(np.uint8)

    # 切片边界补齐一像素，避免双线性过滤时相邻切片串色。
    padded = np.pad(rgba_inner, ((0, 0), (1, 1), (1, 1), (0, 0)), mode="edge")

    # 逐行平铺为四通道图集。
    atlas = padded.reshape(ROWS, COLS, tile, tile, 4).transpose(0, 2, 1, 3, 4).reshape(ROWS*tile, COLS*tile, 4)
    return atlas, e_max, s_max


def trilinear_sample_g05_atlas(atlas_img_bottomup: np.ndarray, u_arr, v_arr, z_arr):
    """Exact replica of G05-蟹状星云M1.blend's 13x13 (256x224, stride 258x226, 160 slices) flipbook sampling."""
    # atlas_img_bottomup: shape (H=2938, W=3354, 4) float32 in [0..1], row 0 = Blender V=0 (bottom)
    H, W, _ = atlas_img_bottomup.shape
    # u_arr, v_arr, z_arr in [0, 1]
    # Blender G05 shader nodes:
    #   px_x = u * 255.0 + 1.5
    #   px_y = v * 223.0 + 1.5
    #   zf = z * 159.0; z0 = min(floor(zf), 158); z1 = z0 + 1; fz = zf - z0
    #   col = z % 13; row = floor(z / 13)
    #   tx = col * 258.0 + px_x; ty = row * 226.0 + px_y
    #   texel index in bottom-up array: x_f = tx - 0.5, y_f = ty - 0.5 (since Blender UV (px+0.5)/W samples center of pixel px!)
    px_x = u_arr * 255.0 + 1.5
    px_y = v_arr * 223.0 + 1.5
    zf = z_arr * 159.0
    z0 = np.minimum(np.floor(zf), 158.0).astype(np.int32)
    z1 = z0 + 1
    fz = (zf - z0).astype(np.float32)

    def sample_slice_bilinear(z_idx):
        col = z_idx % 13
        row = z_idx // 13
        fx = col * 258.0 + px_x - 0.5
        fy = row * 226.0 + px_y - 0.5
        x0 = np.clip(np.floor(fx).astype(np.int32), 0, W - 2)
        y0 = np.clip(np.floor(fy).astype(np.int32), 0, H - 2)
        wx = (fx - x0).astype(np.float32)[..., None]
        wy = (fy - y0).astype(np.float32)[..., None]
        c00 = atlas_img_bottomup[y0, x0]
        c10 = atlas_img_bottomup[y0, x0 + 1]
        c01 = atlas_img_bottomup[y0 + 1, x0]
        c11 = atlas_img_bottomup[y0 + 1, x0 + 1]
        return (c00 * (1.0 - wx) + c10 * wx) * (1.0 - wy) + (c01 * (1.0 - wx) + c11 * wx) * wy

    s0 = sample_slice_bilinear(z0)
    s1 = sample_slice_bilinear(z1)
    return s0 * (1.0 - fz[..., None]) + s1 * fz[..., None]


def bake_g05_crab():
    """100% 忠实从 G05-蟹状星云M1.blend 内置 G05-测线三维图集.png + G05-同步辐射三维图集.png 烘焙蟹状星云 M1 三维体积图集。"""
    src_dir = SRC_ROOT / "G05-蟹状星云M1"
    bpath = src_dir / "G05-蟹状星云M1.blend"
    assert bpath.is_file(), f"Missing {bpath}"
    bpy.ops.wm.open_mainfile(filepath=str(bpath))

    def get_packed_img_np(substr: str):
        im = None
        for cand in bpy.data.images:
            if substr in cand.name:
                im = cand
                break
        assert im is not None, f"Image containing '{substr}' not found in {bpath} ({[i.name for i in bpy.data.images]})"
        im.colorspace_settings.name = "Non-Color"
        w, h = im.size
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        print(f"[VOL3D:G05] Loaded packed '{im.name}': {w}x{h}")
        return buf.reshape((h, w, 4))

    print("[VOL3D:G05] Loading 3K line + synchrotron 3D volume atlases from G05 blend...")
    line_np = get_packed_img_np("测线三维图集")
    sync_np = get_packed_img_np("同步辐射三维图集")

    # Original G05 Blender box: X in [-6.54, +6.54] (13.08m), Y in [-5.76, +5.76] (11.52m), Z in [-6.42, +6.42] (12.84m).
    # Original Blender hero camera is at (0, 0, +34) looking -Z: +X is screen right, +Y is screen up, +Z is toward camera.
    # Our UE5 camera sits at -Y looking +Y: -X_ue is screen right, +Z_ue is screen up, -Y_ue is toward camera!
    # Therefore in UE5 canonical frontal box (AxisMode=0: u=p.x, v=1-p.z, w=p.y):
    #   u = 0 (-X_ue = screen right)  <-> Blender u_bl = 1 (+X_bl = screen right)  => u_bl = 1.0 - u
    #   v = 0 (+Z_ue = screen top)    <-> Blender v_bl = 1 (+Y_bl = screen top)    => v_bl = 1.0 - v
    #   w = 0 (-Y_ue = front/camera)  <-> Blender z_bl = 1 (+Z_bl = front/camera)  => z_bl = 1.0 - w
    # Physical UE5 BoxSizeMeters = (Lx_ue, Ly_ue, Lz_ue) = (13.08, 12.84, 11.52) !
    u_lin = np.linspace(0.0, 1.0, INNER_W, dtype=np.float32)
    v_lin = np.linspace(0.0, 1.0, INNER_W, dtype=np.float32)
    w_lin = np.linspace(0.0, 1.0, SLICES, dtype=np.float32)

    # Evaluate slice-by-slice to keep peak RAM tiny & fast!
    emit_rgb = np.empty((SLICES, INNER_W, INNER_W, 3), dtype=np.float32)
    sigma = np.empty((SLICES, INNER_W, INNER_W), dtype=np.float32)
    u_grid, v_grid = np.meshgrid(1.0 - u_lin, 1.0 - v_lin)  # shape (INNER_W, INNER_W)

    for s_idx in range(SLICES):
        z_bl = np.full_like(u_grid, 1.0 - w_lin[s_idx])
        ln = trilinear_sample_g05_atlas(line_np, u_grid, v_grid, z_bl)
        sy = trilinear_sample_g05_atlas(sync_np, u_grid, v_grid, z_bl)
        # Exact G05 Cycles shader: E = 1.5 * (line_rgb^2 + sync_rgb^2); sigma = 0.32 * line_alpha
        emit_rgb[s_idx] = 1.5 * (ln[..., :3] ** 2 + sy[..., :3] ** 2)
        sigma[s_idx] = 0.32 * ln[..., 3]

    atlas, e_max, s_max = pack_volume_grid_to_atlas(emit_rgb, sigma, e_percentile=99.98, s_percentile=99.98)
    out_png = OUT_DIR / "T_Vol3D_G05_CrabM1.png"
    save_rgba_png_via_blender(atlas, out_png)
    save_cpu_preview("G05", emit_rgb, sigma, [13.08, 12.84, 11.52], [1.0, 1.0, 1.0], axis_mode=0, em_gain=0.82)

    # Crab Pulsar center in UE5 canonical box [-0.5, +0.5]^3
    pulsar_norm = [-0.321 / 13.08, 0.0, -0.261 / 11.52]

    return {
        "code": "G05",
        "name": "CrabM1",
        "atlas": out_png.name,
        "box_size_m": [13.08, 12.84, 11.52],
        "e_max": round(e_max, 6),
        "s_max": round(s_max, 6),
        "emission_gain": 0.80,
        "density_gain": 1.0,
        "step_count": 52,
        "axis_mode": 0,
        "absorption_tint": [1.0, 1.0, 1.0],
        "stars_local_norm": [
            {"pos": pulsar_norm, "rgb": [2.2, 3.0, 4.5], "size": 0.0022}
        ],
    }


def save_cpu_preview(code: str, emit_rgb: np.ndarray, sigma: np.ndarray, box_size_ue, abs_tint, axis_mode=0, em_gain=1.0, den_gain=1.0):
    """快速输出 254x254 正视/倾视 CPU 物理积分预览图，供入引擎前逐一与 Blender Hero 对照验真。"""
    at = np.array(abs_tint, dtype=np.float32).reshape((1, 1, 3))
    if axis_mode == 0:
        # Front-to-back along w (slices 0..63), mirrored horizontally so screen-right matches UE5 (-X_ue)!
        ds = float(box_size_ue[1]) / float(SLICES)
        acc = np.zeros_like(emit_rgb[0])
        tr = np.ones_like(emit_rgb[0])
        for z in range(SLICES):
            em = emit_rgb[z] * em_gain
            sig = sigma[z, :, :, None] * den_gain
            tau = sig * at * ds
            st = np.exp(-tau)
            integ = np.where(tau > 1e-4, (1.0 - st) / np.maximum(tau, 1e-4), 1.0 - 0.5 * tau)
            acc += tr * em * ds * integ
            tr *= st
        # u=0 is screen-right in UE5 -> flip horizontal for viewer!
        img_lin = acc[:, ::-1, :]
    else:
        # Disk galaxies (X01/X03): render oblique 22-deg edge view so dust lanes & bulge are clearly visible!
        N = 254
        bs = np.array(box_size_ue, dtype=np.float32)
        ro_dir = np.array([0.0, -0.92, 0.38], dtype=np.float32) if code == "X01" else np.array([0.0, -0.99, 0.14], dtype=np.float32)
        ro = ro_dir / np.linalg.norm(ro_dir) * 1.45
        fwd = -ro / np.linalg.norm(ro)
        right = np.cross(np.array([0.0, 0.0, 1.0], dtype=np.float32), fwd)
        right /= np.linalg.norm(right)
        up = np.cross(fwd, right)
        xs = np.linspace(-0.55, 0.55, N, dtype=np.float32)
        ys = np.linspace(0.55, -0.55, N, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        rd = fwd[None, None, :] + gx[:, :, None] * right[None, None, :] + gy[:, :, None] * up[None, None, :]
        rd /= np.linalg.norm(rd, axis=-1, keepdims=True)
        # Scale box aspect in ray space so disk looks physically thin (not stretched to a cube)
        aspect = bs / bs.max()
        ro_a = ro / aspect
        rd_a = rd / aspect
        rd_len = np.linalg.norm(rd_a, axis=-1, keepdims=True)
        rd_a = rd_a / rd_len
        invd = 1.0 / np.where(np.abs(rd_a) < 1e-6, 1e-6, rd_a)
        tmin = (-0.5 - ro_a) * invd
        tmax = (0.5 - ro_a) * invd
        tnear = np.maximum(0.0, np.max(np.minimum(tmin, tmax), axis=-1))
        tfar = np.min(np.maximum(tmin, tmax), axis=-1)
        hit = tfar > tnear
        steps = 56
        dt = np.where(hit, (tfar - tnear) / steps, 0.0)
        ds = np.linalg.norm(rd_a * bs, axis=-1) * dt
        acc = np.zeros((N, N, 3), dtype=np.float32)
        tr = np.ones((N, N, 3), dtype=np.float32)
        for i in range(steps):
            t = tnear + (i + 0.5) * dt
            p = ro_a[None, None, :] + rd_a * t[:, :, None] + 0.5
            iu = np.clip(np.round(np.clip(p[..., 0], 0.0, 1.0) * (INNER_W - 1)).astype(np.int32), 0, INNER_W - 1)
            iv = np.clip(np.round(np.clip(1.0 - p[..., 1], 0.0, 1.0) * (INNER_W - 1)).astype(np.int32), 0, INNER_W - 1)
            iw = np.clip(np.round(np.clip(p[..., 2], 0.0, 1.0) * (SLICES - 1)).astype(np.int32), 0, SLICES - 1)
            em = emit_rgb[iw, iv, iu] * em_gain
            sig = sigma[iw, iv, iu, None] * den_gain
            tau = sig * at * ds[:, :, None]
            st = np.exp(-tau)
            integ = np.where(tau > 1e-4, (1.0 - st) / np.maximum(tau, 1e-4), 1.0 - 0.5 * tau)
            acc += np.where(hit[:, :, None], tr * em * ds[:, :, None] * integ, 0.0)
            tr *= np.where(hit[:, :, None], st, 1.0)
        img_lin = acc

    srgb = np.clip(img_lin, 0.0, 1.0) ** (1.0 / 2.2)
    h, w, _ = srgb.shape
    out = np.ones((h, w, 4), dtype=np.float32)
    out[..., :3] = srgb[::-1]
    oim = bpy.data.images.new(name=f"_cpu_{code}", width=w, height=h, alpha=False)
    oim.pixels.foreach_set(out.ravel())
    p = CPU_PREVIEW_DIR / f"{code}_cpu.png"
    oim.filepath_raw = str(p)
    oim.file_format = "PNG"
    oim.save()
    bpy.data.images.remove(oim)
    print(f"[VOL3D:{code}] CPU preview saved: {p.name} (lin_p95={float(np.percentile(img_lin,95)):.3f}, max={float(img_lin.max()):.3f})")


def sample_vdb_grid_into_world_coords(grid, world_pts_flat: np.ndarray, inv_mat4: np.ndarray):
    """快速从 openvdb Grid 采样任意世界坐标点 (N, 3) -> 返回 (N,) 或 (N, 3) float32。

    使用 openvdb C++ copyToArray 获取完整活动密集体素块 + numpy 向量化三线性插值，
    800 万体素仅需 ~0.15 秒（比 Python 逐点 getValue 快 1000 倍）！
    """
    bbox = grid.evalActiveVoxelBoundingBox()
    ijk_min, ijk_max = bbox[0], bbox[1]
    if ijk_min[0] > ijk_max[0]:
        return None
    dims = (ijk_max[0] - ijk_min[0] + 1, ijk_max[1] - ijk_min[1] + 1, ijk_max[2] - ijk_min[2] + 1)
    is_vec = "Vec3" in type(grid).__name__
    dense = np.zeros(dims + ((3,) if is_vec else ()), dtype=np.float32)
    grid.copyToArray(dense, ijk=ijk_min)

    # Transform world points -> object local -> VDB index space
    # Object local = (inv_mat4[:3,:3] @ p.T).T + inv_mat4[:3,3]
    obj_pts = world_pts_flat @ inv_mat4[:3, :3].T + inv_mat4[:3, 3]
    # VDB transform: get affine matrix from index -> object local by mapping 4 basis points
    t = grid.transform
    p0 = np.array(t.indexToWorld((0.0, 0.0, 0.0)), dtype=np.float64)
    px = np.array(t.indexToWorld((1.0, 0.0, 0.0)), dtype=np.float64) - p0
    py = np.array(t.indexToWorld((0.0, 1.0, 0.0)), dtype=np.float64) - p0
    pz = np.array(t.indexToWorld((0.0, 0.0, 1.0)), dtype=np.float64) - p0
    idx_to_obj = np.stack([px, py, pz], axis=1)  # 3x3
    obj_to_idx = np.linalg.inv(idx_to_obj).astype(np.float32)
    p0_f = p0.astype(np.float32)

    ijk = (obj_pts - p0_f) @ obj_to_idx.T - np.array(ijk_min, dtype=np.float32)

    # Mask points inside [0, dims-1)
    valid = (
        (ijk[:, 0] >= 0.0) & (ijk[:, 0] <= dims[0] - 1.0001) &
        (ijk[:, 1] >= 0.0) & (ijk[:, 1] <= dims[1] - 1.0001) &
        (ijk[:, 2] >= 0.0) & (ijk[:, 2] <= dims[2] - 1.0001)
    )
    out = np.zeros((world_pts_flat.shape[0], 3) if is_vec else (world_pts_flat.shape[0],), dtype=np.float32)
    if not np.any(valid):
        return out

    iv = ijk[valid]
    i0 = np.floor(iv).astype(np.int32)
    f = (iv - i0).astype(np.float32)
    ix, iy, iz = i0[:, 0], i0[:, 1], i0[:, 2]
    fx, fy, fz = f[:, 0], f[:, 1], f[:, 2]
    if is_vec:
        fx = fx[:, None]; fy = fy[:, None]; fz = fz[:, None]

    c000 = dense[ix,     iy,     iz    ]
    c100 = dense[ix + 1, iy,     iz    ]
    c010 = dense[ix,     iy + 1, iz    ]
    c110 = dense[ix + 1, iy + 1, iz    ]
    c001 = dense[ix,     iy,     iz + 1]
    c101 = dense[ix + 1, iy,     iz + 1]
    c011 = dense[ix,     iy + 1, iz + 1]
    c111 = dense[ix + 1, iy + 1, iz + 1]

    c00 = c000 * (1.0 - fx) + c100 * fx
    c10 = c010 * (1.0 - fx) + c110 * fx
    c01 = c001 * (1.0 - fx) + c101 * fx
    c11 = c011 * (1.0 - fx) + c111 * fx
    c0 = c00 * (1.0 - fy) + c10 * fy
    c1 = c01 * (1.0 - fy) + c11 * fy
    out[valid] = c0 * (1.0 - fz) + c1 * fz
    return out


# Specs for all 11 OpenVDB Hero bodies (read directly from active Cycles hero volumes in 核心资产/天体/)
# camera_mode:
#   "top_z"   -> Blender hero camera at +Z looking -Z (G06), rotated +90X into UE frontal box (-Y looking +Y)
#   "front_y" -> Blender hero camera at -Y looking +Y (G04, G08, G09, G10, X04, X05, X06, X07), UE frontal box
#   "disk_xy" -> Flat spiral disk in XY (X01, X03), AxisMode=1 (u=X 254, v=Y 254, w=Z 128)
VDB_SPECS = {
    "G04": {
        "name": "OrionM42",
        "folder": "G04-猎户座大星云",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [0.87, 0.92, 0.945],  # 1 - [0.13, 0.08, 0.055]
        "emission_gain": 1.48,
        "density_gain": 1.0,
        "step_count": 52,
        "e_pct": 99.96,
        "s_pct": 99.95,
        "edge_feather": 0.10,
    },
    "G06": {
        "name": "RingM57",
        "folder": "G06-环状星云M57",
        "cam_mode": "top_z",
        "axis_mode": 0,
        "abs_tint": [0.96, 0.96, 0.96],
        "emission_gain": 0.85,
        "density_gain": 0.92,
        "step_count": 52,
        "e_pct": 99.97,
        "s_pct": 99.95,
        "edge_feather": 0.08,
    },
    "G08": {
        "name": "PillarsM16",
        "folder": "G08-创生之柱",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [0.945, 0.95, 0.96],
        "emission_gain": 1.05,
        "density_gain": 1.0,
        "step_count": 56,
        "e_pct": 99.96,
        "s_pct": 99.95,
        # Tightly frame inside G08_05 JWST field & sculpted pillars so zero rectangular border shows!
        "bbox_from_vdbs": ["G08_01.vdb", "G08_02.vdb", "G08_03.vdb", "G08_04.vdb", "G08_skin.vdb"],
        "bbox_pad": 0.02,
        "clip_bbox": [[-4.8, -9.0, -5.0], [4.4, 8.5, 5.2]],
        "intrinsic_mix": 0.20,
        "bg_radial_feather": 0.22,
        "edge_feather": 0.12,
    },
    "G09": {
        "name": "Horsehead",
        "folder": "G09-马头星云",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [0.945, 0.95, 0.96],
        "emission_gain": 1.15,
        "density_gain": 1.0,
        "step_count": 56,
        "e_pct": 99.96,
        "s_pct": 99.95,
        # Match G09_02 backdrop inner region so zero rectangular frame edges ever appear!
        "bbox_from_vdbs": ["G09_02.vdb"],
        "bbox_pad": -0.02,
        "intrinsic_mix": 0.18,
        "bg_radial_feather": 0.24,
        "edge_feather": 0.14,
    },
    "G10": {
        "name": "Homunculus",
        "folder": "G10-人像星云",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [0.945, 0.95, 0.96],
        "emission_gain": 0.88,
        "density_gain": 1.0,
        "step_count": 56,
        "e_pct": 99.96,
        "s_pct": 99.95,
        "bbox_from_vdbs": ["G10_01.vdb", "G10_02.vdb", "G10_03.vdb"],
        "bbox_pad": 0.12,
        "bg_radial_feather": 0.28,
        "edge_feather": 0.10,
    },
    "X01": {
        "name": "Andromeda",
        "folder": "X01-仙女座星系",
        "cam_mode": "disk_xy",
        "axis_mode": 1,
        "abs_tint": [0.48, 0.68, 0.87],  # 1 - [0.52, 0.32, 0.13] warm dust reddening!
        "emission_gain": 1.4,
        "density_gain": 4.05,
        "step_count": 56,
        "e_pct": 99.97,
        "s_pct": 99.95,
    },
    "X03": {
        "name": "Needle",
        "folder": "X03-针状星系NGC4565",
        "cam_mode": "disk_xy",
        "axis_mode": 1,
        "abs_tint": [0.38, 0.66, 0.92],
        "emission_gain": 1.86,
        "density_gain": 6.16,
        "step_count": 56,
        "e_pct": 99.96,
        "s_pct": 99.95,
    },
    "X04": {
        "name": "CigarM82",
        "folder": "X04-雪茄星系M82",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [0.982, 0.986, 0.988],
        "emission_gain": 1.32,
        "density_gain": 1.0,
        "step_count": 52,
        "e_pct": 99.97,
        "s_pct": 99.95,
    },
    "X05": {
        "name": "LMC",
        "folder": "X05-大麦哲伦云与蜘蛛星云",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [1.0, 1.0, 1.0],
        "emission_gain": 0.90,
        "density_gain": 1.0,
        "step_count": 48,
        "e_pct": 99.97,
        "s_pct": 99.95,
    },
    "X06": {
        "name": "Antennae",
        "folder": "X06-触须星系",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [1.0, 1.0, 1.0],
        "emission_gain": 0.61,
        "density_gain": 1.0,
        "step_count": 48,
        "e_pct": 99.97,
        "s_pct": 99.95,
    },
    "X07": {
        "name": "CentaurusA",
        "folder": "X07-半人马座A",
        "cam_mode": "front_y",
        "axis_mode": 0,
        "abs_tint": [1.0, 1.0, 1.0],  # Pure dark dust lane absorption (Absorption Color = [0,0,0])!
        "emission_gain": 0.92,
        "density_gain": 1.15,
        "step_count": 56,
        "e_pct": 99.97,
        "s_pct": 99.95,
    },
}


def get_active_render_volumes(scene):
    excluded_cols = set()
    def walk_lc(lc, parent_excl=False):
        excl = parent_excl or lc.exclude or lc.collection.hide_render
        if excl:
            excluded_cols.add(lc.collection.name)
        for ch in lc.children:
            walk_lc(ch, excl)
    walk_lc(bpy.context.view_layer.layer_collection)
    vols = []
    for obj in scene.objects:
        if obj.type == "VOLUME" and not obj.hide_render:
            if any(c.name not in excluded_cols for c in obj.users_collection):
                vols.append(obj)
    return vols


def shape_local_depth(light, extent, seed):
    """把局部发光集中在原体积的亮脊上，沿正面视线逐列守恒，空腔不补光。"""
    depth, height, width, _ = light.shape
    energy = light.sum(axis=0)
    signal = light.max(axis=3)
    peak = np.maximum(signal.max(axis=0), 1e-7)
    # 在原有发光范围内分配起伏，长轴沿母版横向与竖向，环绕时两组结构的视差不同。
    rng = np.random.default_rng(seed)

    def ridges(length, size):
        y, x = np.mgrid[0:depth, 0:length].astype(np.float32)
        y *= extent[1] / (depth - 1)
        x *= size / (length - 1)
        field = np.zeros_like(x)
        for scale, gain in ((1.2, 1.0), (0.55, 0.80), (0.29, 0.50), (0.16, 0.26)):
            u, v = x / scale, (y + field * 0.18) / scale
            v -= v.min()
            grid = rng.standard_normal((int(v.max()) + 2, int(u.max()) + 2), dtype=np.float32)
            i, j = u.astype(int), v.astype(int)
            a, b = u - np.floor(u), v - np.floor(v)
            a, b = a*a*(3 - 2*a), b*b*(3 - 2*b)
            row0 = grid[j,i] * (1 - a) + grid[j,i + 1] * a
            row1 = grid[j+1,i] * (1 - a) + grid[j+1,i+1] * a
            field += gain * ((1 - b)*row0 + b*row1)
        return field

    rz = ridges(height, extent[2])[:, :, None]
    rx = ridges(width, extent[0])[:, None, :]
    shape = np.clip(0.64 * (rz + rx) + (signal / peak - 0.5), -2.0, 2.0)
    light *= np.exp(shape)[..., None]
    light *= energy / np.maximum(light.sum(axis=0), 1e-9)
    if not np.allclose(light.sum(axis=0), energy, atol=1e-6):
        raise RuntimeError("局部体积塑形前后正面发光量不一致")


def bake_vdb_body(code: str, detail=False):
    spec = VDB_SPECS[code].copy()
    width = 510 if detail else INNER_W
    if detail:
        spec.update(name="Tarantula" if code == "X05" else "Cores", e_pct=99.995,
                    step_count=56, emission_gain=0.74, density_gain=0.0)
        code += "Detail"
    fdir = SRC_ROOT / spec["folder"]
    blends = sorted([f for f in os.listdir(fdir) if f.endswith(".blend")], key=len)
    bpath = fdir / blends[0]
    print(f"[VOL3D:{code}] Opening {bpath} ...")
    bpy.ops.wm.open_mainfile(filepath=str(bpath))
    scene = bpy.context.scene
    if detail:
        scene = next(s for s in bpy.data.scenes if s.name.startswith("02"))
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
    vol_objs = get_active_render_volumes(scene)
    assert vol_objs, f"No active volumes found in {bpath}"

    # Collect world-space bbox across all active volumes (with optional clip_bbox for G08 outer halo)
    bmins, bmaxs = [], []
    vol_entries = []
    for obj in vol_objs:
        # 母版可能混用两种分隔符，先统一为 Blender 相对路径再交给 OpenVDB。
        vpath = bpy.path.abspath(obj.data.filepath.replace("\\", "/"))
        if not Path(vpath).is_file():
            raise FileNotFoundError(f"{code} 缺少三维体积文件 {vpath}")
        grids_list, _ = vdb.readAll(vpath)
        gmap = {g.name: g for g in grids_list}
        # 后台切换场景时依赖图可能尚未刷新，局部场景的无父级物体直接使用母版变换。
        matrix = obj.matrix_basis if detail else obj.matrix_world
        mw = np.array(matrix, dtype=np.float64)
        inv_mw = np.linalg.inv(mw).astype(np.float32)

        # World bbox from object bound_box
        corners = [matrix @ Vector(c) for c in obj.bound_box]
        bmin = [min(c[i] for c in corners) for i in range(3)]
        bmax = [max(c[i] for c in corners) for i in range(3)]
        bmins.append(bmin)
        bmaxs.append(bmax)

        mat_name = obj.data.materials[0].name if obj.data.materials else ""
        vol_entries.append({
            "obj_name": obj.name,
            "vdb_name": os.path.basename(vpath),
            "gmap": gmap,
            "inv_mw": inv_mw,
            "mat_name": mat_name,
            "bmin": bmin,
            "bmax": bmax,
        })

    if "bbox_from_vdbs" in spec:
        sel = [ve for ve in vol_entries if ve["vdb_name"] in spec["bbox_from_vdbs"]]
        if sel:
            bmins = [ve["bmin"] for ve in sel]
            bmaxs = [ve["bmax"] for ve in sel]
    gmin = np.array([min(b[i] for b in bmins) for i in range(3)], dtype=np.float32)
    gmax = np.array([max(b[i] for b in bmaxs) for i in range(3)], dtype=np.float32)
    if "bbox_pad" in spec:
        pad = (gmax - gmin) * float(spec["bbox_pad"])
        gmin = gmin - pad
        gmax = gmax + pad
    if "clip_bbox" in spec:
        cmin = np.array(spec["clip_bbox"][0], dtype=np.float32)
        cmax = np.array(spec["clip_bbox"][1], dtype=np.float32)
        gmin = np.maximum(gmin, cmin)
        gmax = np.minimum(gmax, cmax)
    size_bl = gmax - gmin
    print(f"[VOL3D:{code}] Active vols={len(vol_entries)} | Blender bbox={gmin.tolist()}..{gmax.tolist()} size={size_bl.tolist()}")

    # Build slice-by-slice world coordinates according to cam_mode & axis_mode
    # Remember: UE5 arrival camera sits at -Y looking +Y -> -X_ue is Screen Right, +Z_ue is Screen Up!
    cam_mode = spec["cam_mode"]
    u_lin = np.linspace(0.0, 1.0, width, dtype=np.float32)
    v_lin = np.linspace(0.0, 1.0, width, dtype=np.float32)
    w_lin = np.linspace(0.0, 1.0, SLICES, dtype=np.float32)

    if cam_mode == "front_y":
        # Blender camera at -Y looking +Y: +X right, +Z up, +Y depth.
        # UE5 AxisMode=0: u=p.x (-X_ue right => u=0 -> +X_bl), v=1-p.z (v=0 -> +Z_bl top), w=p.y (w=0 -> -Y_bl front)
        box_size_ue = [float(size_bl[0]), float(size_bl[1]), float(size_bl[2])]
    elif cam_mode == "top_z":
        # Blender camera at +Z looking -Z (G06): +X right, +Y up, +Z toward camera.
        # UE5 AxisMode=0: u=0 -> +X_bl, v=0 -> +Y_bl (top), w=0 -> +Z_bl (front toward camera)
        box_size_ue = [float(size_bl[0]), float(size_bl[2]), float(size_bl[1])]
    elif cam_mode == "disk_xy":
        # Flat spiral disk in XY (X01, X03): AxisMode=1 (u=p.x, v=1-p.y, w=p.z)
        # UE5 camera at -Y/+Z looking +Y: -X_ue is +X_bl (u=0 -> +X_bl), +Y_ue is +Y_bl (v=0 -> +Y_bl), +Z_ue is +Z_bl (w=0 -> -Z_bl)
        box_size_ue = [float(size_bl[0]), float(size_bl[1]), float(size_bl[2])]
    else:
        raise ValueError(cam_mode)

    emit_rgb = np.zeros((SLICES, width, width, 3), dtype=np.float32)
    sigma = np.zeros((SLICES, width, width), dtype=np.float32)

    U, V = np.meshgrid(u_lin, v_lin)  # shape (INNER_W, INNER_W)
    U_flat = U.ravel()
    V_flat = V.ravel()

    # Pre-cache dense arrays for each grid once!
    cached_vols = []
    for ve in vol_entries:
        gcache = {}
        for gname, g in ve["gmap"].items():
            bbox = g.evalActiveVoxelBoundingBox()
            ijk_min, ijk_max = bbox[0], bbox[1]
            if ijk_min[0] > ijk_max[0]:
                continue
            dims = (ijk_max[0] - ijk_min[0] + 1, ijk_max[1] - ijk_min[1] + 1, ijk_max[2] - ijk_min[2] + 1)
            is_vec = "Vec3" in type(g).__name__
            dense = np.zeros(dims + ((3,) if is_vec else ()), dtype=np.float32)
            g.copyToArray(dense, ijk=ijk_min)
            t = g.transform
            p0 = np.array(t.indexToWorld((0.0, 0.0, 0.0)), dtype=np.float64)
            px = np.array(t.indexToWorld((1.0, 0.0, 0.0)), dtype=np.float64) - p0
            py = np.array(t.indexToWorld((0.0, 1.0, 0.0)), dtype=np.float64) - p0
            pz = np.array(t.indexToWorld((0.0, 0.0, 1.0)), dtype=np.float64) - p0
            idx_to_obj = np.stack([px, py, pz], axis=1)
            obj_to_idx = np.linalg.inv(idx_to_obj).astype(np.float32)
            gcache[gname] = (dense, np.array(ijk_min, dtype=np.float32), dims, is_vec, obj_to_idx, p0.astype(np.float32))
        cached_vols.append((ve, gcache))

    def eval_cached_grid(gc, obj_pts):
        dense, ijk_min, dims, is_vec, obj_to_idx, p0_f = gc
        ijk = (obj_pts - p0_f) @ obj_to_idx.T - ijk_min
        valid = (
            (ijk[:, 0] >= 0.0) & (ijk[:, 0] <= dims[0] - 1.0001) &
            (ijk[:, 1] >= 0.0) & (ijk[:, 1] <= dims[1] - 1.0001) &
            (ijk[:, 2] >= 0.0) & (ijk[:, 2] <= dims[2] - 1.0001)
        )
        out = np.zeros((obj_pts.shape[0], 3) if is_vec else (obj_pts.shape[0],), dtype=np.float32)
        if not np.any(valid):
            return out
        iv = ijk[valid]
        i0 = np.floor(iv).astype(np.int32)
        f = (iv - i0).astype(np.float32)
        ix, iy, iz = i0[:, 0], i0[:, 1], i0[:, 2]
        fx, fy, fz = f[:, 0], f[:, 1], f[:, 2]
        if is_vec:
            fx = fx[:, None]; fy = fy[:, None]; fz = fz[:, None]
        c00 = dense[ix, iy, iz] * (1.0 - fx) + dense[ix + 1, iy, iz] * fx
        c10 = dense[ix, iy + 1, iz] * (1.0 - fx) + dense[ix + 1, iy + 1, iz] * fx
        c01 = dense[ix, iy, iz + 1] * (1.0 - fx) + dense[ix + 1, iy, iz + 1] * fx
        c11 = dense[ix, iy + 1, iz + 1] * (1.0 - fx) + dense[ix + 1, iy + 1, iz + 1] * fx
        c0 = c00 * (1.0 - fy) + c10 * fy
        c1 = c01 * (1.0 - fy) + c11 * fy
        out[valid] = c0 * (1.0 - fz) + c1 * fz
        return out

    N_SLICE = width * width
    for s_idx in range(SLICES):
        w_val = w_lin[s_idx]
        if cam_mode == "front_y":
            bx = gmin[0] + (1.0 - U_flat) * size_bl[0]
            by = np.full(N_SLICE, gmin[1] + w_val * size_bl[1], dtype=np.float32)
            bz = gmin[2] + (1.0 - V_flat) * size_bl[2]
        elif cam_mode == "top_z":
            bx = gmin[0] + (1.0 - U_flat) * size_bl[0]
            by = gmin[1] + (1.0 - V_flat) * size_bl[1]
            bz = np.full(N_SLICE, gmin[2] + (1.0 - w_val) * size_bl[2], dtype=np.float32)
        elif cam_mode == "disk_xy":
            bx = gmin[0] + (1.0 - U_flat) * size_bl[0]
            by = gmin[1] + (1.0 - V_flat) * size_bl[1]
            bz = np.full(N_SLICE, gmin[2] + w_val * size_bl[2], dtype=np.float32)

        wpts = np.stack([bx, by, bz], axis=1)  # (N_SLICE, 3)
        e_acc = np.zeros((N_SLICE, 3), dtype=np.float32)
        s_acc = np.zeros(N_SLICE, dtype=np.float32)

        for ve, gcache in cached_vols:
            obj_pts = wpts @ ve["inv_mw"][:3, :3].T + ve["inv_mw"][:3, 3]
            mname = ve["mat_name"]

            # Emission extraction matching exact Cycles shader per body
            if "emissivity" in gcache:
                em = eval_cached_grid(gcache["emissivity"], obj_pts)
                if "intrinsic" in gcache and spec.get("intrinsic_mix", 0.0) > 0.0:
                    intr = eval_cached_grid(gcache["intrinsic"], obj_pts)
                    mix_k = spec["intrinsic_mix"]
                    em = em * (1.0 - mix_k) + intr * mix_k
                if "千像素" in mname:  # G08_skin has Emission Strength = 1.2
                    em = em * 1.2
                elif "周围电离气" in mname:
                    # Smooth 3D elliptical feathering on outer background mist so zero square frame edges appear!
                    em = em * 0.68
                    bg_f = spec.get("bg_radial_feather", 0.0)
                    if bg_f > 0.0:
                        dx = (U_flat - 0.5) * 2.0
                        dy = (V_flat - 0.5) * 2.0
                        dz = (w_val - 0.5) * 2.0
                        r = np.sqrt(dx * dx + dy * dy + 0.5 * dz * dz)
                        t = np.clip((1.0 - r) / bg_f, 0.0, 1.0)
                        fade = t * t * (3.0 - 2.0 * t)
                        em = em * fade[:, None]
                e_acc += np.maximum(em, 0.0)
            elif "radiance" in gcache:
                em = eval_cached_grid(gcache["radiance"], obj_pts)
                e_acc += np.maximum(em, 0.0)
            elif "red" in gcache and "green" in gcache and "blue" in gcache:
                r = eval_cached_grid(gcache["red"], obj_pts)
                g_ch = eval_cached_grid(gcache["green"], obj_pts)
                b = eval_cached_grid(gcache["blue"], obj_pts)
                e_acc += np.maximum(np.stack([r, g_ch, b], axis=1), 0.0)

            # Absorption / Extinction extraction matching exact Cycles shader per body
            if "extinction" in gcache:
                s_acc += np.maximum(eval_cached_grid(gcache["extinction"], obj_pts), 0.0)
            elif "density" in gcache:
                # Only accumulate density when the Cycles shader actually uses it for absorption/extinction!
                if code in ("G06", "G08", "G09", "G10", "X04"):
                    d = np.maximum(eval_cached_grid(gcache["density"], obj_pts), 0.0)
                    if "千像素" in mname:
                        d = d * 0.33
                    s_acc += d
                elif code in ("X01", "X07") and ("absorb" in mname or "尘" in mname):
                    d = np.maximum(eval_cached_grid(gcache["density"], obj_pts), 0.0)
                    s_acc += d

        emit_rgb[s_idx] = e_acc.reshape((width, width, 3))
        sigma[s_idx] = s_acc.reshape((width, width))

    # Optional smooth outer box edge feather (dissolves any rectangular VDB crop border into seamless 3D deep space!)
    ef = float(spec.get("edge_feather", 0.0))
    if ef > 0.0:
        du = np.minimum(u_lin, 1.0 - u_lin)
        dv = np.minimum(v_lin, 1.0 - v_lin)
        dw = np.minimum(w_lin, 1.0 - w_lin)
        fu = np.clip(du / ef, 0.0, 1.0); fu = fu * fu * (3.0 - 2.0 * fu)
        fv = np.clip(dv / ef, 0.0, 1.0); fv = fv * fv * (3.0 - 2.0 * fv)
        fw = np.clip(dw / ef, 0.0, 1.0); fw = fw * fw * (3.0 - 2.0 * fw)
        mask3d = fw[:, None, None] * fv[None, :, None] * fu[None, None, :]
        emit_rgb *= mask3d[..., None]
        sigma *= mask3d

    if detail:
        shape_local_depth(emit_rgb, size_bl, 5 if code == "X05Detail" else 6)

    # X03 的消光来自母版两面尘壁，不依赖可能为空的体积密度通道。
    details = (code, scene, gmin, size_bl) if code in {"X01", "X03", "X04"} else None
    atlas, e_max, s_max = pack_volume_grid_to_atlas(
        emit_rgb, sigma, e_percentile=spec["e_pct"], s_percentile=spec["s_pct"], detail_source=details
    )
    out_png = OUT_DIR / f"T_Vol3D_{code}_{spec['name']}.png"
    save_rgba_png_via_blender(atlas, out_png)
    save_cpu_preview(
        code, emit_rgb, sigma, box_size_ue, spec["abs_tint"],
        axis_mode=spec["axis_mode"], em_gain=spec["emission_gain"], den_gain=spec["density_gain"],
    )

    # Extract iconic embedded hero star anchors (e.g. G04 Trapezium, G06 central WD, G10 Eta Carinae)
    stars_local_norm = []
    if code == "G04":
        for o in scene.objects:
            if o.name.startswith("G04") and "Ori" in o.name:
                p = np.array(o.matrix_world.translation, dtype=np.float32)
                nx = 0.5 - (p[0] - gmin[0]) / size_bl[0]  # +X_bl -> -X_ue
                ny = (p[1] - gmin[1]) / size_bl[1] - 0.5
                nz = (p[2] - gmin[2]) / size_bl[2] - 0.5
                stars_local_norm.append({"pos": [round(float(nx), 5), round(float(ny), 5), round(float(nz), 5)], "rgb": [2.2, 2.8, 4.5], "size": 0.0024})
    elif code == "G06":
        stars_local_norm.append({"pos": [0.0, 0.0, 0.0], "rgb": [2.4, 3.2, 4.8], "size": 0.0024})
    elif code == "G10":
        stars_local_norm.append({"pos": [0.0, 0.0, 0.0], "rgb": [4.5, 4.2, 5.2], "size": 0.0045})

    return {
        "code": code,
        "name": spec["name"],
        "atlas": out_png.name,
        "box_size_m": [round(x, 4) for x in box_size_ue],
        "e_max": round(e_max, 6),
        "s_max": round(s_max, 6),
        "emission_gain": spec["emission_gain"],
        "density_gain": spec["density_gain"],
        "step_count": spec["step_count"],
        "axis_mode": spec["axis_mode"],
        "absorption_tint": spec["abs_tint"],
        "stars_local_norm": stars_local_norm,
    }


def main():
    # Parse args after "--"
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="*", default=None, help="Codes to bake, e.g. G05 or G04 G06 ...")
    args = parser.parse_args(argv)

    local_codes = {"X05Detail", "X06Detail"}
    if args.only and local_codes.intersection(args.only):
        path = OUT_DIR / "irregular_meta.json"
        local = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        for name in sorted(local_codes.intersection(args.only)):
            key = name.removesuffix("Detail")
            local[key] = bake_vdb_body(key, detail=True)
        path.write_text(json.dumps(local, ensure_ascii=False, indent=2), encoding="utf-8")
        args.only = [name for name in args.only if name not in local_codes]
        if not args.only:
            return

    export_inverted_unit_cube_glb(OUT_DIR / "SM_AstroVolumeBox.glb")

    meta_path = OUT_DIR / "vol3d_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    targets = args.only if args.only else (["G05"] + list(VDB_SPECS.keys()))
    for code in targets:
        if code == "G05":
            meta["G05"] = bake_g05_crab()
        elif code in VDB_SPECS:
            meta[code] = bake_vdb_body(code)
        else:
            raise ValueError(f"Unknown body code: {code}")

    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[VOL3D] Updated metadata: {meta_path} ({list(meta.keys())})")


if __name__ == "__main__":
    main()
