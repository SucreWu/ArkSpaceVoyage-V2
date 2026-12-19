"""把 Blender 定植记录与编入安卓原生库的布局逐项对齐。默认只检查，可另存新的候选布局。"""
from pathlib import Path
import argparse
import json
import math
from collections import Counter

root=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--file",type=Path,default=root/"ArtSource/Blender/Interior/Hydroponics/v015_Refit02/单格.json")
parser.add_argument("--new",type=Path,help="另存 .inl 的新路径，不能覆盖现有源文件")
args=parser.parse_args()
stem=root/"Source/ArkSpaceVoyage/Private/ArkHydroLayout.inl"
data=json.loads(args.file.read_text(encoding="utf-8-sig"))
spots=data["杯位"]
columns=["x","y","z","stage","yaw","scale"]
if len(spots)!=10 or Counter(s["stage"] for s in spots)!={-1:1,0:2,1:3,2:4}:
    raise ValueError("保留一个空杯，幼苗、展叶和成熟叶冠应为 2、3、4 株")
if len(set((s["x"],s["y"]) for s in spots))!=len(spots):
    raise ValueError("杯位重复")
lines=["        // 由 Blender 单格清单导出，空杯生长期用 −1 表示，位置单位为米。"]
for cell in spots:
    if not all(math.isfinite(cell[k]) for k in columns) or cell["scale"]<=0:
        raise ValueError("位置、旋转或比例无效")
    if abs(cell["z"]-(.129+.009*cell["x"]))>1e-6:
        raise ValueError("杯座未贴合浅槽坡度")
    lines.append("        {"+", ".join(format(cell[k],".9g") for k in columns)+"},")
expected="\n".join(lines)+"\n"
if args.new:
    with args.new.open("x",encoding="utf-8",newline="\n") as f:
        f.write(expected)
    print("新布局已单独生成，核对差异后再集成")
elif stem.read_text("utf8")!=expected:
    raise ValueError("运行时布局与 Blender 清单不符，需重新导出和编译")
else:
    print("布局核对通过，10 个杯位、9 株作物、1 个空杯")
