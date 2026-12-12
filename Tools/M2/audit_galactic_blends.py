"""Inspect packed images and scene objects inside G01-G12 .blend files (read-only)."""
import json
from pathlib import Path

import bpy

project = Path(__file__).resolve().parents[2]
root = project / "核心资产/天体"
report = {}
for folder in sorted(root.iterdir()):
    if not folder.is_dir() or not folder.name.startswith("G"):
        continue
    blends = sorted(folder.glob("*.blend"))
    if not blends:
        continue
    bpy.ops.wm.open_mainfile(filepath=str(blends[0]), load_ui=False, use_scripts=False)
    imgs = []
    for im in bpy.data.images:
        w, h = im.size[0], im.size[1]
        # 内嵌贴图不再依赖作者机器上的原始目录。
        packed = im.packed_file is not None
        fp = Path(im.filepath.replace("\\", "/")).name if packed else im.filepath
        imgs.append({"name": im.name, "size": [w, h], "packed": packed, "fp": fp})
    objs = []
    for o in bpy.data.objects:
        if o.type == "MESH":
            objs.append({"name": o.name, "polys": len(o.data.polygons), "dims": [round(x, 2) for x in o.dimensions]})
    report[folder.name] = {"blend": blends[0].name, "images": imgs, "meshes": objs[:15], "total_meshes": len(objs)}

out = project / "Saved/M0Checks/g01_g12_blend_audit.json"
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
print("已写入银河系模型检查报告", out)
