"""检查 UE 实拍的连续性和复拍一致性，补足仅核对相机坐标时看不到的空画面。"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def read_gray(folder, label):
    with Image.open(folder / f"{label}_00000.png") as image:
        return np.asarray(image.convert("L"), dtype=np.float32)


def check_frames(folder, key):
    """同次运行中比较两次全景和两次侧视，亮度按八位灰度统计。"""
    def shot(name):
        return read_gray(folder, f"{key}_{name}")

    def difference(left, right):
        return round(float(np.abs(shot(left) - shot(right)).mean()), 4)

    report = {
        "进站与返回平均灰度差": difference("a", "p200"),
        "侧面与复拍平均灰度差": difference("side", "replay"),
        "侧面灰度超过225的比例": round(float((shot("side") > 225).mean()), 6),
    }
    if report["进站与返回平均灰度差"] > 1 or report["侧面与复拍平均灰度差"] > 1:
        raise ValueError(f"{key} 全景或复拍不一致，请检查体积显示和材质编译状态，测量值为 {report}")
    if (folder / f"{key}_p000_00000.png").exists():
        # 排除单个亮星和小面积的船体，统计每帧具有可见亮度的区域。
        counts = []
        for frame in range(210):
            gray = shot(f"p{frame:03d}")
            counts.append(float((gray > 95).mean()))
        report["连续帧数"] = len(counts)
        report["最小亮区比例"] = round(min(counts), 6)
        if min(counts) < 0.003:
            raise ValueError(f"{key} 第 {counts.index(min(counts))} 帧亮区过小，请核查画面")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="局部观测实拍目录")
    args = parser.parse_args()
    result = json.loads((args.folder / "result.json").read_text(encoding="utf-8"))
    if not result.get("通过"):
        raise ValueError("UE 局部观测流程未通过，请先核对实拍结果")
    report = {key: check_frames(args.folder, key) for key in ("X05", "X06")}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
