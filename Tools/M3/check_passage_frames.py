"""检查真实航线采集结果，逐帧校验进度、空白画面与返回全景时的差异。"""
import argparse
import json
from pathlib import Path

import numpy as np

from check_irregular_frames import read_gray


def audit(folder, code, frames):
    def read(label):
        return read_gray(folder, code+"_"+label)

    drift = float(np.abs(read("wide")-read("return")).mean())
    if drift > 1:
        raise ValueError(f"{code} 返回全景后构图发生变化，平均灰度差 {drift}")
    for i in range(11):
        progress = frames[f"{code}_k{i:02}"][0]
        if not i/10 - 0.0001 <= progress <= i/10 + 0.01:
            raise ValueError(f"{code} 航程采样缺失或顺序错误，位置 {i}")
    labels = sorted(k for k in frames if k.startswith(code+"_p"))
    if not labels:
        raise ValueError(f"{code} 缺少连续帧，请设置 ARK_PASSAGE_CLIP")
    bright = []
    pale = []
    prev = None
    for i, label in enumerate(labels):
        progress = frames[label][0]
        if label != f"{code}_p{i:03}" or (prev is not None and progress <= prev):
            raise ValueError(f"{code} 连续帧缺失或进度未推进，位置 {label}")
        prev = progress
        gray = read_gray(folder, label)
        bright.append(float((gray > 64).mean()))
        pale.append(float((gray >= 248).mean()))
    if min(bright) < 0.001 or max(pale) > 0.24:
        raise ValueError(f"{code} 存在大面积空白或泛白画面，请复看第 {bright.index(min(bright))} 和 {pale.index(max(pale))} 帧")
    return {"连续帧":len(labels), "全景平均灰度差":round(drift,4),
            "最小亮区比例":round(min(bright),6), "最大近白比例":round(max(pale),6)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="+", help="银河和河外航线独立实拍目录")
    args = parser.parse_args()
    metrics = {}
    for folder in args.folders:
        result = json.loads((folder/"result.json").read_text(encoding="utf-8"))
        if not result.get("通过"):
            raise ValueError(f"{folder} 尚未通过游戏内的航线检查")
        for code in result["转速"]:
            if code in metrics:
                raise ValueError("航线重复 " + code)
            metrics[code] = audit(folder, code, result["画面"])
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
