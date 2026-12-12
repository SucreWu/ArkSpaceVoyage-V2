"""从现有移动代理和三维图集重新烘焙昴星团的两层宽尘幕与马头星云的体积下缘。"""
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates


HERO = Path(__file__).resolve().parents[2] / "ArtSource/Derived/Hero36"
DEST = HERO / "DustEdges"


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(rng, x, y):
    """在连续坐标中采样固定种子的低频场，避免重复的等距波纹。"""
    x, y = np.broadcast_arrays(x - x.min(), y - y.min())
    grid = rng.standard_normal((int(y.max()) + 5, int(x.max()) + 5), dtype=np.float32)
    return map_coordinates(grid, [y + 2, x + 2], order=3, mode="nearest")


def veil(source, layer):
    """只保留代理原有的宽尘幕光量与渐隐范围，沿局部流向分配疏密。"""
    rng = np.random.default_rng(5030 + layer)
    y, x = np.mgrid[0:512, 0:512].astype(np.float32) / 511
    envelope = gaussian_filter(source[..., 3].astype(np.float32), (8.5, 2.5))
    base = map_coordinates(envelope, [y * (len(envelope) - 1), x * (envelope.shape[1] - 1)], order=1)
    bend = noise(rng, 2.1 * x, 2.9 * y)
    ripple = noise(rng, 5.2 * x, 8.1 * y)
    u = x + 0.05 * bend
    v = y + 0.062 * bend + 0.016 * ripple + (0.135 if layer else -0.075) * x
    fiber = (0.67 * noise(rng, u * 3.1, v * 14.8)
             + 0.43 * noise(rng, u * 7.9, v * 54.3)
             + 0.21 * noise(rng, u * 19.1, v * 139.7))
    # 固定到各自的空间曲面，近、远尘层使用不同相位。四周完全透明，防止显出网格边界。
    edge = smoothstep(0, 0.13, np.minimum(x, 1 - x)) * smoothstep(0, 0.11, np.minimum(y, 1 - y))
    alpha = base * edge * np.exp(np.clip(0.48 * bend + fiber, -2.6, 1.8))
    alpha *= source[..., 3].mean() / max(alpha.mean(), 1e-6)
    tint = np.clip(0.92 + 0.056 * fiber + 0.055 * ripple, 0.71, 1.06)
    rgba = np.empty((*x.shape, 4), dtype=np.uint8)
    rgba[..., :3] = np.rint(tint[..., None] * source[len(source) // 2, source.shape[1] // 2, :3])
    rgba[..., 3] = np.rint(np.clip(alpha, 0, 88))
    if abs(rgba[..., 3].mean() / source[..., 3].mean() - 1) > 0.09:
        raise RuntimeError("昴星团的宽尘幕平均透明度偏离原模型过多")
    return rgba


def pleiades():
    """只取移动档 009、010 号材质的宽尘幕，保留九颗主星和两层 IC 349 近景。"""
    raw = (HERO / "G03_Pleiades.glb").read_bytes()
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + length])
    for i in range(2):
        tex = doc["materials"][9 + i]["emissiveTexture"]["index"]
        image = doc["images"][doc["textures"][tex]["source"]]
        if image["name"] != f"T_G03_Pleiades_{i:03d}":
            raise RuntimeError("昴星团宽尘幕贴图名称已变更")
        buf = doc["bufferViews"][image["bufferView"]]
        start = 28 + length + buf.get("byteOffset", 0)
        with Image.open(io.BytesIO(raw[start:start + buf["byteLength"]])) as src:
            rgba = veil(np.asarray(src.convert("RGBA")), i)
        # 原导入器为发光和底色分别建了同一图像的两个资源，沿用两处绑定。
        for suffix in ("", "1"):
            Image.fromarray(rgba).save(DEST / (image["name"] + suffix + ".png"))
        print(f"昴星团第 {i + 1} 层宽尘幕已烘焙，平均透明度 {rgba[..., 3].mean() / 255:.3%}")


def horsehead():
    """依据原体积的深度和横向位置软化下缘，保留顶缘及其余区域的立体细节。"""
    folder = HERO / "Vol3D"
    meta = json.loads((folder / "vol3d_meta.json").read_text(encoding="utf-8"))["G09"]
    with Image.open(folder / meta["atlas"]) as src:
        raw = np.asarray(src.convert("RGBA"))
    if raw.shape != (2048, 2048, 4) or meta["axis_mode"] != 0:
        raise RuntimeError("马头星云体积图集规格已变更")
    field = raw.reshape(8, 256, 8, 256, 4).transpose(0, 2, 1, 3, 4).reshape(64, 256, 256, 4)
    inner = field[:, 1:-1, 1:-1].copy()
    rng = np.random.default_rng(509)
    depth, x = np.mgrid[0:64, 0:254].astype(np.float32)
    depth /= 63
    x /= 253
    # 在盒内定义随横向和深度变化的收束区，柱底两侧早于中央消隐。
    offset = (0.041 * noise(rng, 2.8 * x, 1.6 * depth)
              + 0.013 * noise(rng, 10 * x, 4.8 * depth)
              + 0.006 * noise(rng, 24 * x, 9.9 * depth))
    floor = np.clip(0.044 + offset + 0.12 * (2 * x - 1) ** 2, 0.015, 0.17)
    z = np.arange(253, -1, -1, dtype=np.float32)[None, :, None] / 253
    fade = smoothstep(floor[:, None, :], floor[:, None, :] + 0.166, z)
    # 原图集对发光和消光均采用平方根编码，二者必须同步淡出。
    inner = np.rint(inner * np.sqrt(fade)[..., None]).astype(np.uint8)
    if not np.array_equal(inner[:, :160], field[:, 1:161, 1:-1]) or np.any(inner[:, -1]):
        raise RuntimeError("马头星云顶缘或体积底部校验失败")
    padded = np.pad(inner, ((0, 0), (1, 1), (1, 1), (0, 0)), mode="edge")
    atlas = padded.reshape(8, 8, 256, 256, 4).transpose(0, 2, 1, 3, 4).reshape(raw.shape)
    Image.fromarray(atlas).save(DEST / meta["atlas"])
    print("马头星云 64 层下缘已烘焙，上方 160 行体素保持一致")


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    pleiades()
    horsehead()
