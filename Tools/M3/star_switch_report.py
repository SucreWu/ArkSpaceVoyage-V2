"""汇总 verify_star_switch.py 的就绪时间、UE 地图载入及星层分段数据。"""
import argparse
import json
import math
from pathlib import Path
import re
from statistics import median


def stats(data):
    values = sorted(data)
    return {"次数": len(values), "中位数": round(median(values), 3),
            "P95": round(values[math.ceil(len(values)*0.95)-1], 3), "最大": round(values[-1], 3)}


def summarize(directory):
    results = json.loads((directory / "result.json").read_text("utf-8"))
    log = (directory / "run.log").read_text("utf-8-sig", errors="replace")
    report = {"通过": results["通过"], "单位": "毫秒", "切站": {}, "地图载入": {}, "星层构建": {}, "星层复用": {}}
    if "错误" in results:
        report["错误"] = results["错误"].strip().splitlines()[-1]
    for name in ("同图", "跨图"):
        samples = [sample for sample in results["切站"] if sample["分组"] == name]
        if samples:
            report["切站"][name] = {key: stats(s[key] for s in samples)
                                   for key in ("派发毫秒", "就绪毫秒", "最长帧毫秒")}
    # UE 载入计时含关卡 BeginPlay。单独保留首次启动，截去最后的快速连点试验。
    loads = re.findall(r"LogLoad: Took ([\d.]+) seconds to LoadMap\(/Game/Voyage/Maps/((?:Extra)?[Gg]alactic_Cruise)\)", log)
    cross_count = sum(s["分组"] == "跨图" for s in results["切站"])
    if loads:
        report["首次载入"] = round(float(loads[0][0])*1000, 3)
    grouped = {}
    for seconds, name in loads[1:1+cross_count]:
        grouped.setdefault(name, []).append(float(seconds)*1000)
    report["地图载入"] = {name: stats(values) for name, values in grouped.items()}
    costs = {}
    for code, text in re.findall(r"星层构建 (\w+) 星点=\d+ (.+?)毫秒", log):
        for phase, value in re.findall(r"(\w+)=([\d.]+)", text):
            costs.setdefault(code, {}).setdefault(phase, []).append(float(value))
    for code, phases in costs.items():
        report["星层构建"][code] = {name: stats(values) for name, values in phases.items()}
    hits = {}
    for code, value in re.findall(r"星层复用 (\w+) 耗时=([\d.]+)毫秒", log):
        hits.setdefault(code, []).append(float(value))
    report["星层复用"] = {code: stats(values) for code, values in hits.items()}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, metavar="目录", nargs="+", help="一个或多个包含 run.log 和 result.json 的走查目录")
    for folder in parser.parse_args().folders:
        content = json.dumps(summarize(folder), ensure_ascii=False, indent=2)
        (folder / "timings.json").write_text(content, encoding="utf-8")
        print(folder, content)
