"""在 Blender 后台直接烘焙 E01 内嵌的银盘、消光和星场，保留原始星位与曝光。"""

from pathlib import Path

import bpy
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "核心资产/宇宙空间场景/E01-银河远景/E01-银河远景.blend"
OUTPUT = ROOT / "ArtSource/Derived/M0/E01/T_E01_MilkyWay.png"


def layer(name):
    """从当前材质取得线性辐亮度与求值后的亮度参数。"""
    material = next(m for m in bpy.data.materials if m.name.startswith(name + "｜"))
    nodes = material.node_tree.nodes
    image = next(n.image for n in nodes if n.type == "TEX_ENVIRONMENT")
    gain = next(n.outputs[0].default_value for n in nodes if n.type == "VALUE")
    data = np.empty((image.size[1], image.size[0], 4), dtype=np.float32)
    image.pixels.foreach_get(data.ravel())
    return data, gain


def bake():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), load_ui=False, use_scripts=False)
    disk, disk_gain = layer("银盘")
    dust, dust_gain = layer("暗尘")
    stars, star_gain = layer("恒星")
    h, w = stars.shape[:2]
    if disk.shape != dust.shape or (h, w) != (disk.shape[0] * 2, disk.shape[1] * 2):
        raise ValueError("请检查 E01 母版中的银盘、尘带和远星分辨率")
    # 依照原材质顺序，只对银盘施加消光。天球经线连续，纬度在两极夹紧。
    disk[:, :, :3] *= disk_gain
    disk[:, :, :3] *= 1.0 + (dust[:, :, :3] - 1.0) * dust_gain
    del dust
    stars[:, :, :3] *= star_gain
    stars[:, :, 3] = 1.0
    # 星场保持 8192 × 4096 原始采样，对较低频的银盘做双线性插值。
    for y in range(h):
        row = y // 2
        other = min(max(row + (1 if y % 2 else -1), 0), h // 2 - 1)
        strip = disk[row, :, :3] * 0.75 + disk[other, :, :3] * 0.25
        stars[y, ::2, :3] += strip * 0.75 + np.roll(strip, 1, axis=0) * 0.25
        stars[y, 1::2, :3] += strip * 0.75 + np.roll(strip, -1, axis=0) * 0.25
    del disk
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 40
    scene.render.dither_intensity = 0.0
    output = bpy.data.images.new("银河全天合成", width=w, height=h, float_buffer=True)
    output.pixels.foreach_set(stars.ravel())
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    output.save_render(str(OUTPUT), scene=scene)
    print(f"已完成银河全天烘焙，分辨率 {w} × {h}，路径 {OUTPUT}")


if __name__ == "__main__":
    bake()
