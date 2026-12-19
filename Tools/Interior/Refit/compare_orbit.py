"""校验旧 Orbit13 机位与 7B 移动预览的实际坐标、原图和差异，原图不改写。"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[3]
old = root / "Saved/Cabin/Orbit13/RouteFinal"
new = Path(sys.argv[1]).resolve()
read = lambda folder: json.loads((folder / "result.json").read_text(encoding="utf-8-sig"))
a, b = read(old), read(new)
assert a["passed"] and b["passed"]
pairs = []
for index in ("10", "11", "12", "13c", "14", "14b", "21", "01", "02", "08"):
    [key] = [k for k in b["positions"] if k.split("_")[0] == index]
    [ref], [current] = [list(folder.glob(key + "*.png")) for folder in (old, new)]
    rgb, now = [np.asarray(Image.open(f).convert("RGB"), dtype=np.int16) for f in (ref, current)]
    assert rgb.shape == now.shape == (720, 1280, 3)
    diff = np.abs(rgb - now)
    row = {"机位": key, "类型": "必拍" if len(pairs)<7 else "旧线回归", "原图": str(ref.relative_to(root)),
           "新图": current.name, "光心米": b["positions"][key], "旧光心米": a["positions"][key],
           "位置误差毫米": round(1000 * math.dist(a["positions"][key], b["positions"][key]), 3),
           "平均绝对误差": round(float(diff.mean()), 3),
           "通道差大于8像素占比": round(float((diff.max(axis=2)>8).mean()), 6),
           "原图哈希": hashlib.sha256(ref.read_bytes()).hexdigest(), "新图哈希": hashlib.sha256(current.read_bytes()).hexdigest()}
    print(key, row["位置误差毫米"], row["平均绝对误差"], row["通道差大于8像素占比"])
    pairs.append(row)
(new/"机位对照.json").write_text(json.dumps(pairs,ensure_ascii=False,indent=2), encoding="utf-8")
if any(d["位置误差毫米"]>20 for d in pairs):
    raise SystemExit("存在超过 2 厘米的机位差，请检查输入与固定步长")
