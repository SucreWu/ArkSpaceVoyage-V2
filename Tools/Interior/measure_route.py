"""汇总带 -ArkRouteStats 的 UE 日志，或冷启动已安装的安卓开发包并记录人工走查。

python Tools/Interior/measure_route.py --log Saved/Cabin/Run/run.log
python Tools/Interior/measure_route.py --serial 设备序列号 --backend Vulkan --seconds 1200
python Tools/Interior/measure_route.py --serial 设备序列号 --backend OpenGL --focus-dust

安卓模式会停止并重启游戏进程，不清空存档或系统日志。前 15 分钟热机，随后手动走查。
"""
import argparse
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess
import time


SAMPLE = re.compile(r"漫游采样 场景=(\S+) 常驻=([\d.]+) 帧=(\S+)")
META = re.compile(r'Metadata set\s*:\s*([\w.]+)="([^"]+)"')
MODULE = re.compile(r"\bLogArkSpaceVoyage:\s*Display:\s*月舰原生游戏模块已启动(?:（[^）]*）)?\s*$")
EPOCH = re.compile(r"^\s*(\d{10}\.\d+)")
WARMUP = 900


def distribution(values):
    data = sorted(values)
    if not data:
        return None
    return {"样本": len(data), "平均": round(sum(data)/len(data), 3), "中位数": round(median(data), 3),
            "P95": data[math.ceil(0.95*len(data))-1], "最长": data[-1]}


def statistics(rows):
    frames, game, render, gpu, rss = zip(*rows)
    total = sum(frames)
    long_frames = sum(v > 50 for v in frames)
    # 不对逐帧 FPS 求算术平均。GPU 为零代表这一帧没有可用的硬件计时。
    return {"采样秒": round(total/1000, 3), "平均帧率": round(len(rows)*1000/total, 3),
            "帧间隔毫秒": distribution(frames), "游戏线程毫秒": distribution(game),
            "渲染线程毫秒": distribution(render), "GPU毫秒": distribution(v for v in gpu if v > 0),
            "超过50毫秒帧数": long_frames, "每分钟超过50毫秒帧数": round(long_frames*60000/total, 3),
            "采样常驻峰值MiB": max(rss)}


def summarize(path, started=None):
    scenes = defaultdict(list)
    warm = defaultdict(list)
    metadata = {}
    report = {"源日志": str(path), "启动模块": False, "实际后端": None, "OpenGL ES版本": None, "启动参数": [],
              "首图": None, "损坏批次行号": [], "元数据": metadata}
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            timestamp = EPOCH.match(line)
            if started is not None and (not timestamp or float(timestamp[1]) < started):
                continue
            if "漫游采样 场景=" not in line:
                item = META.search(line)
                if item and item[1] in {"buildversion", "verbatimrhiname", "rhiname", "rhifeaturelevel", "gpu",
                                       "gpudriver", "deviceprofile", "systemresolution.resx", "systemresolution.resy"}:
                    metadata[item[1]] = item[2]
                if MODULE.search(line):
                    report["启动模块"] = True
                if "LogInit: Command Line:" in line or "adb am start command line override:" in line:
                    report["启动参数"] = re.findall(
                        r"(?i)(?<!\S)-(?:ArkRouteStats|ArkFocusDust|ArkLegacyMirrors|detectvulkan|OpenGL|"
                        r"UseFixedTimeStep|FPS=\d+|featureleveles31|Res[XY]=\d+)(?!\S)", line)
                version = re.search(r"GL_VERSION:\s*OpenGL ES ([\d.]+)", line)
                if version:
                    report["OpenGL ES版本"] = version[1]
                load = re.search(r"LogLoad: Took ([\d.]+) seconds to LoadMap\(([^)]+)\)", line)
                if load and not report["首图"]:
                    report["首图"] = {"地图": load[2], "加载毫秒": round(float(load[1])*1000, 2)}
                continue
            match = SAMPLE.search(line)
            if not match:
                report["损坏批次行号"].append(number)
                continue
            scene, rss, raw = match.groups()
            try:
                batch = [tuple(map(float, frame.split("/"))) + (float(rss),) for frame in raw.split(",")]
                if any(len(row) != 5 or row[0] <= 0 or not all(math.isfinite(v) and v >= 0 for v in row)
                       for row in batch):
                    raise ValueError
            except ValueError:
                report["损坏批次行号"].append(number)
                continue
            scenes[scene].extend(batch)
            # 热机起点为首个采样批次，以帧间隔倒推该批起始时间。跨界批次保留在全程数据中。
            if timestamp:
                begin = float(timestamp[1])-sum(row[0] for row in batch)/1000
                first = report.setdefault("首次采样设备时间", begin)
                if begin-first >= WARMUP:
                    warm[scene].extend(batch)
    report["实际后端"] = metadata.get("verbatimrhiname")
    report["全程分场景"] = {key: statistics(rows) for key, rows in scenes.items()}
    report["热机15分钟后分场景"] = {key: statistics(rows) for key, rows in warm.items()}
    return report


def collect(args, output):
    adb = [args.adb, "-s", args.serial]

    def run(*params):
        result = subprocess.run([*adb, *params], capture_output=True, text=True, encoding="utf-8",
                                errors="replace", check=True, timeout=120)
        return result.stdout.strip()

    if run("get-state") != "device" or not run("shell", "pm", "path", args.package).startswith("package:"):
        raise RuntimeError("设备未就绪或未找到指定开发包")
    package = run("shell", "dumpsys", "package", args.package)
    cmd = ("-detectvulkan" if args.backend == "Vulkan" else "-OpenGL") + " -ArkRouteStats"
    if args.focus_dust:
        cmd += " -ArkFocusDust"
    device = {"设备": run("shell", "getprop", "ro.product.model"), "安卓版本": run("shell", "getprop", "ro.build.version.release"),
              "屏幕": run("shell", "wm", "size"), "包名": args.package, "请求后端": args.backend,
              "版本": [s.strip() for s in package.splitlines() if "versionCode=" in s or "versionName=" in s],
              "命令行": cmd, "采集秒数": args.seconds, "启动设备时间": int(run("shell", "date", "+%s"))}
    launch = run("shell", "am", "start", "-S", "-W", "-n", args.package + "/com.epicgames.unreal.GameActivity",
                 "--es", "cmdline", f"'{cmd}'")
    (output / "launch.txt").write_text(launch, encoding="utf-8")
    if not re.search(r"^Status:\s*ok\s*$", launch, re.M):
        raise RuntimeError("应用启动失败，详见 launch.txt")
    pid = run("shell", "pidof", "-s", args.package)
    if not pid.isdecimal():
        raise RuntimeError("未找到游戏主进程")
    device["进程"] = pid
    manifest = output / "device.json"
    manifest.write_text(json.dumps(device, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"开始采集 {args.seconds} 秒。请热机 15 分钟，再按固定路线进舰、合焦、换层、离舰及巡航。", flush=True)
    # 只跟踪本次目标进程，持续写到主机，避免设备环形缓冲区覆盖冷启动记录。
    path = output / "game.log"
    with path.open("wb") as log:
        reader = subprocess.Popen([*adb, "logcat", "-v", "epoch", f"--pid={pid}"], stdout=log)
        try:
            reader.wait(timeout=args.seconds)
            raise RuntimeError("设备日志流提前结束，请检查连接和 game.log")
        except subprocess.TimeoutExpired:
            pass
        finally:
            if reader.poll() is None:
                reader.terminate()
                reader.wait(timeout=10)
    device["进程仍在运行"] = subprocess.run([*adb, "shell", "pidof", "-s", args.package], capture_output=True,
                                          timeout=10).stdout.strip() == pid.encode()
    manifest.write_text(json.dumps(device, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, device


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--log", type=Path, help="已采集的 UE 日志")
    source.add_argument("--serial", help="安卓设备序列号")
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--backend", choices=("Vulkan", "OpenGL"))
    parser.add_argument("--package", default="com.arkspacevoyage.v2")
    parser.add_argument("--seconds", type=int, default=1200)
    parser.add_argument("--focus-dust", action="store_true")
    parser.add_argument("--out", type=Path, help="输出目录")
    args = parser.parse_args()
    if args.seconds < 1 or not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", args.package):
        parser.error("请检查包名和采集时间")
    if args.serial and not args.backend:
        parser.error("请用 --backend 指定请求后端")
    output = args.out or (args.log.parent if args.log else Path(__file__).resolve().parents[2] / "Saved" / "Cabin"
                          / datetime.now().strftime("Android-%Y%m%d-%H%M%S"))
    output.mkdir(parents=True, exist_ok=bool(args.log))
    path, device = (args.log, {}) if args.log else collect(args, output)
    if args.log and path.name == "game.log" and path.with_name("device.json").is_file():
        device = json.loads(path.with_name("device.json").read_text(encoding="utf-8"))
    report = summarize(path, device.get("启动设备时间"))
    errors = []
    if device:
        report["安卓设备"] = device
        if not device.get("进程仍在运行") or not report["启动模块"] or not report["首图"]:
            errors.append("缺少完整启动记录或游戏进程已结束")
        if report["实际后端"] != device["请求后端"]:
            errors.append("实际后端与请求不符或未确认")
        if device["请求后端"] == "OpenGL" and report["OpenGL ES版本"] != "3.2":
            errors.append("未确认 OpenGL ES 3.2")
        if not set(device["命令行"].lower().split()).issubset(s.lower() for s in report["启动参数"]):
            errors.append("启动日志未确认全部采样参数")
    if not report["全程分场景"] or report["损坏批次行号"]:
        errors.append("没有有效采样或采样不完整，请检查 -ArkRouteStats 及原始日志")
    report["异常"] = errors
    target = output / "route_stats.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"共 {len(report['全程分场景'])} 个场景，报告保存到 {target}")
    if errors:
        raise SystemExit("；".join(errors))


if __name__ == "__main__":
    main()
