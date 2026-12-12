"""将 Blender 的三维谱线、暗尘和脉冲星束烘焙为移动端双线性切片。

先用 Blender 执行同目录 extract_nebula_detail.py，再由含 NumPy、SciPy、Pillow 的系统 Python 执行本脚本，
最后在 UE 中执行 import_nebula_detail.py。模型来源和署名见 docs/art/第一批/G04 与 docs/art/第五批/G05。
猎户座内腔参考 https://science.nasa.gov/asset/hubble/3d-fly-through-of-the-orion-nebula/
蟹状丝网参考 https://science.nasa.gov/asset/webb/crab-nebula-nircam-and-miri-image/
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Saved/OrionCrab"
OUT = ROOT / "ArtSource/Derived/Hero36/Vol3D"
META = json.loads((OUT / "vol3d_meta.json").read_text("utf-8"))


def sample2d(data, u, v):
    coords = (v * (data.shape[0] - 1), u * (data.shape[1] - 1))
    return map_coordinates(data, coords, order=1, mode="nearest")


def grid(width):
    y, x = np.mgrid[0:width, 0:width].astype(np.float32) / (width - 1)
    return x, y


def detail_ratios(key, rgb):
    # 仅保留观测的局部亮度差，材质在前后发光层各自的重心采样。无体积覆盖处不产生任何颜色。
    y = rgb @ np.array([0.21, 0.72, 0.07], np.float32)
    local = gaussian_filter(y, 1.15) + 0.022
    broad = gaussian_filter(y, 8.0) + 0.022
    ratio = np.clip((local / broad) ** 1.48, 0.31, 2.35)
    narrow = np.clip((y + 0.022) / local, 0.63, 1.42)
    field = np.clip(np.stack([ratio * narrow, ratio, broad * 2], axis=2), 0, 3)
    Image.fromarray(np.rint(field * 85).astype(np.uint8)).save(OUT / f"T_NebulaRidges_{key}.png", compress_level=2)


def pack(key, light, dust, cols, gain, den, steps):
    count, width, _ = dust.shape
    tile = 4096 // cols
    assert width + 2 == tile and count <= cols * cols
    peak = max(1e-5, float(np.percentile(light[light > 1e-5], 99.995)))
    extinction = float(dust.max())
    atlas = np.zeros((4096, 4096, 4), np.uint8)
    for i in range(count):
        x, y = i % cols * tile, i // cols * tile
        rgba = np.dstack((light[i] / peak, dust[i] / extinction))
        encoded = np.rint(255 * np.sqrt(np.clip(rgba, 0, 1))).astype(np.uint8)
        atlas[y:y+tile, x:x+tile] = np.pad(encoded, ((1, 1), (1, 1), (0, 0)), mode="edge")
    path = OUT / f"T_Nebula_{key}.png"
    Image.fromarray(atlas).save(path, compress_level=2)
    spec = dict(META[key], atlas=path.name, e_max=peak, s_max=extinction, emission_gain=gain,
                density_gain=den, step_count=steps, columns=cols, depth=count)
    print(key, "有效体积格", dust.shape, "发光上限", peak, "消光上限", extinction, flush=True)
    return spec


def orion():
    # 母版三维 VDB 已在标准烘焙中积分到 64 层，额外还原三个独立谱线面的实际深度与亮度。
    archive = np.load(SRC / "orion.npz")
    center, size = archive["center"].astype(np.float32), archive["size"].astype(np.float32)
    ref = META["G04"]
    shell = np.asarray(Image.open(OUT / ref["atlas"])).reshape(8, 256, 8, 256, 4)
    base = shell.transpose(0, 2, 1, 3, 4).reshape(64, 256, 256, 4)[:, 1:-1, 1:-1]
    light = np.empty((64, 510, 510, 3), np.float32)
    dust = np.empty((64, 510, 510), np.float32)
    for i, plane in enumerate(base):
        enlarged = Image.fromarray(plane, "RGBa").resize((510, 510), Image.Resampling.BILINEAR)
        field = np.square(np.asarray(enlarged).astype(np.float32) / 255)
        light[i] = field[..., :3] * ref["e_max"] * 0.59
        dust[i] = field[..., 3] * ref["s_max"]

    def mapped(width):
        x, y = grid(width)
        u = 0.5 + ((0.5 - x) * size[0] + center[0]) / 24
        v = 0.5 - ((0.5 - y) * size[2] + center[2]) / 24
        return u, v

    u, v = mapped(510)
    edge = np.clip(np.minimum.reduce([u, v, 1-u, 1-v]) / 0.085, 0, 1)
    edge *= edge * (3 - 2 * edge)
    layers = np.zeros_like(archive["rgb0"])
    for layer in range(3):
        # 可编辑表面均为规则网格，顶点行由北至南，从本帧真实曲面读取深度。
        rgb = archive[f"rgb{layer}"]
        signal = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        layers += signal
        sampled = np.stack([sample2d(gaussian_filter(channel, 0.7), u, v)
                            for channel in signal.transpose(2, 0, 1)], axis=2)
        mid = (0.5 + (sample2d(archive[f"depth{layer}"], u, v) - center[1]) / size[1]) * 63
        spread = (2.25, 1.45, 1.05)[layer]
        amplitude = sampled * edge[..., None] * (1.20 * 63 / size[1] / (2.5066 * spread))
        for i in range(64):
            light[i] += amplitude * np.exp(-0.5 * ((mid-i)/spread)**2)[..., None]
    u, v = mapped(2048)
    detail_ratios("G04", np.stack([sample2d(np.sqrt(ch), u, v) for ch in layers.transpose(2, 0, 1)], axis=2))
    return pack("G04", light, dust, 8, 1.25, 1.10, 66)


def add_pulsar(light):
    # 取母版场景 03 的三维曲线，局部按艺术展示尺度嵌入场景 00 的脉冲星位置。
    archive = np.load(SRC / "pulsar.npz")
    for kind, tint in (("disk", [0.22, 0.63, 0.98]), ("jet", [0.43, 0.77, 1.0])):
        emissive = np.zeros(light.shape[:3], np.float32)
        for name in archive.files:
            if not name.startswith(kind):
                continue
            points = archive[name]
            p = (points - [0.321, -0.261, 0.0]) * 0.72 + [0.321, -0.261, 0.0]
            x, y, z = ((0.5 - p / [13.08, 11.52, 12.84]) * [312, 312, 159]).T
            np.add.at(emissive, tuple(np.rint(idx).astype(int) for idx in (z, y, x)), 1)
        gaussian_filter(emissive, (0.83, 1.25, 1.25), output=emissive)
        emissive = np.minimum(emissive / max(0.001, float(np.percentile(emissive[emissive > 0.001], 98))), 1)
        light += emissive[..., None] * np.asarray(tint, dtype=np.float32) * 0.93


def crab():
    # 以母版场景 00 为坐标，Webb 图与三维测线积分配准后在横向和纵向分别覆盖 91.2% 与 89.8%。
    ref = Image.open(ROOT / "docs/art/第五批/G05/ESA-Webb-原图.jpg")
    rgb = np.asarray(ref, dtype=np.float32) / 255
    x, y = grid(2048)
    u, v = 0.5 - (x-0.5)*1.09668, 0.5 + (y-0.5)*1.11417
    detail_ratios("G05", np.stack([sample2d(ch, u, v) for ch in rgb.transpose(2, 0, 1)], axis=2))
    x, y = grid(313)
    target = np.stack([sample2d(gaussian_filter(ch, 3.0), 0.5-(x-0.5)*1.09668, 0.5+(y-0.5)*1.11417)
                       for ch in rgb.transpose(2, 0, 1)], axis=2)
    lum = target.mean(2)
    contrast = np.clip(((lum+0.04)/(gaussian_filter(lum, 3)+0.04))**1.5, 0.32, 2.0)
    line = np.load(SRC / "line.npy", mmap_mode="r")
    sync = np.load(SRC / "sync.npy", mmap_mode="r")
    light = np.empty((160, 313, 313, 3), np.float32)
    dust = np.empty((160, 313, 313), np.float32)
    for i in range(160):
        shape = (313, 313)
        optical = np.asarray(Image.fromarray(line[i], "RGBa").resize(shape, Image.Resampling.BILINEAR), np.float32)/255
        diffuse = np.asarray(Image.fromarray(sync[i], "RGBa").resize(shape, Image.Resampling.BILINEAR), np.float32)/255
        shell = optical[..., :3]**2
        light[i] = 1.5 * (shell * contrast[..., None] + 0.59 * diffuse[..., :3]**2)
        dust[i] = optical[..., 3] * 0.32
    add_pulsar(light)
    return pack("G05", light, dust, 13, 0.84, 1.1, 90)


if __name__ == "__main__":
    out = {"G04": orion(), "G05": crab()}
    (OUT / "nebula_meta.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

