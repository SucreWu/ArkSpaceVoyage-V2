"""只在海卫一拼图的网线、缺图和极区做相邻采样，原始观测底图保持不变。"""
from pathlib import Path

import numpy as np
from PIL import Image

FOLDER = Path(__file__).resolve().parents[2] / "ArtSource/Derived/Hero36"


def bridge(rows, center, width):
    left = int(center - width)
    right = int(center + width)
    idx = np.arange(left, right + 1) % rows.shape[1]
    t = np.linspace(0, 1, len(idx))[None, :, None]
    rows[:, idx] = np.rint(rows[:, idx[:1]] * (1-t) + rows[:, idx[-1:]] * t)


def bake():
    source = Image.open(FOLDER/"T_S13_Triton_Hero.png").convert("RGB")
    if source.size != (4096, 2048):
        raise ValueError("海卫一底图尺寸已改变，请先复核缺口位置")
    rgb = np.array(source)
    # 原底图的经纬线间隔为 30 度。经线在图像两端环绕，纬线在极点停止。
    for i in range(12):
        bridge(rgb, round(i * 4096 / 12), 5)
    for i in range(1, 6):
        bridge(rgb.transpose(1, 0, 2), round(i * 2048 / 6), 5)
    bridge(rgb[697:800], 1170, 18)
    for pole, depth in ((rgb, 278), (rgb[::-1], 65)):
        ramp = np.linspace(0, 1, depth)[:, None, None]
        ramp = ramp * ramp * (3-2*ramp)
        polar_color = np.median(pole[depth//2:depth:5, ::8], axis=(0, 1))
        pole[:depth] = np.rint(polar_color * (1-ramp) + pole[:depth] * ramp)
    Image.fromarray(rgb).save(FOLDER/"T_S13_TritonClean.png")
    print("海卫一拼图接缝已经烘焙，保留 4096 × 2048 分辨率")


if __name__ == "__main__":
    bake()
