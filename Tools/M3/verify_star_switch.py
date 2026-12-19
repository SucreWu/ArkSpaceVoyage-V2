"""在独立用户目录中，通过星图的实际控制器切站，计时包含跨图重载。

从工程根目录执行以下 PowerShell 命令。UE_ROOT 指向包含 Engine 的安装目录。
$root = (Get-Location).Path.Replace([char]92, '/')
$env:ARK_STAR_OUT = "$root/Saved/Stars/$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Path $env:ARK_STAR_OUT | Out-Null
$entry = "-ExecCmds=py import runpy; runpy.run_path('$root/Tools/M3/verify_star_switch.py')"
& "$env:UE_ROOT/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/ArkSpaceVoyage.uproject" /Game/Voyage/Maps/Extragalactic_Cruise -game -RenderOffScreen -ForceRes -ResX=1280 -ResY=720 -NoSound -NoSplash -unattended -NoLiveCoding -Seconds=240 -EnablePlugins=PythonScriptPlugin -featureleveles31 -NoVSync "-UserDir=$env:ARK_STAR_OUT/user/" "-abslog=$env:ARK_STAR_OUT/run.log" $entry
python Tools/M3/star_switch_report.py $env:ARK_STAR_OUT
"""
import builtins
import json
import math
import os
from pathlib import Path
from time import perf_counter
import traceback
import unreal as ue

OUT = Path(os.environ["ARK_STAR_OUT"]).resolve()
ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve()
LABEL = {"X01": "穿越旋臂", "X02": "飞向伴星系", "X03": "掠过尘带", "X05": "查看蜘蛛星云", "G07": "飞越星海"}
LEVEL = {"X": "Extragalactic_Cruise", "G": "Galactic_Cruise"}
COUNT = int(os.getenv("ARK_STAR_COUNT", "20"))
report = {"切站": [], "统计": {}, "通过": False}


def controller(code):
    level = LEVEL[code[0]]
    world = ue.find_object(None, f"/Game/Voyage/Maps/{level}.{level}")
    return ue.GameplayStatics.get_player_controller(world, 0) if world else None


def warp(origin, target):
    pc = controller(origin)
    if target.startswith("G"):
        pc.warp_to_galactic_body(list(ue.ArkGalacticBody)[6])
    else:
        pc.warp_to_extragalactic_body(list(ue.ArkExtragalacticBody)[int(target[1:])-1])


def ready(code):
    pc = controller(code)
    if not pc or pc.get_voyage_action_label() != LABEL[code]:
        return False
    pawn = pc.get_controlled_pawn()
    layers = pawn.get_components_by_class(ue.ProceduralMeshComponent)
    visible = [layer for layer in layers if layer.is_visible() and layer.get_num_sections()
               and layer.is_mesh_section_visible(0)]
    if code == "X02":
        return len(layers) <= 2 and not visible
    if len(layers) > 2 or len(visible) != 1:
        return False
    # 原版没有组件标签；新版同时核对实际呈现的网格与星图名称。
    tags = visible[0].get_editor_property("component_tags")
    return not tags or code in map(str, tags)


def save():
    (OUT/"result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")


def pause(frames):
    for _ in range(frames):
        yield


def capture(code):
    pc = controller(code)
    path = (OUT / f"{code}_.png").as_posix()
    ue.SystemLibrary.execute_console_command(pc, f'Shot ShowUI filename="{path}"', pc)


def run():
    if OUT not in ROOT.parents or COUNT < 2 or COUNT % 2:
        raise RuntimeError("需要独立用户目录和偶数次往返采样")
    yield from pause(100)
    if not ready("X01"):
        raise RuntimeError("初始仙女座未就绪")
    # 启动时位于 X01。每组交替切换，先定位起点，避免把同图起步混入跨图统计。
    for name, a, b in (("同图", "X01", "X05"), ("跨图", "X05", "G07")):
        if name == "跨图":
            warp("X01", "X05")
            yield from pause(15)
        samples = []
        for i in range(COUNT):
            origin, target = (a, b) if i % 2 == 0 else (b, a)
            if not ready(origin):
                raise RuntimeError(f"{origin} 星图或星层不匹配")
            start = previous = perf_counter()
            warp(origin, target)
            dispatch = (perf_counter() - start) * 1000
            longest = 0
            for _ in range(240):
                yield
                now = perf_counter()
                longest = max(longest, (now-previous)*1000)
                previous = now
                if ready(target):
                    break
            else:
                raise RuntimeError(f"{target} 未按时显示")
            elapsed = (now-start)*1000
            samples.append(elapsed)
            # 继续观察渲染提交后的数帧，计入最长帧，单列切站就绪时间。
            for _ in range(6):
                yield
                now = perf_counter()
                longest = max(longest, (now-previous)*1000)
                previous = now
            if not ready(target):
                raise RuntimeError(f"{target} 就绪后被旧目标覆盖")
            report["切站"].append({"分组": name, "起点": origin, "目标": target,
                               "派发毫秒": round(dispatch, 3), "就绪毫秒": round(elapsed, 3),
                               "最长帧毫秒": round(longest, 3)})
            save()
            if i == COUNT-2 or (i == COUNT-1 and name == "同图"):
                capture(target)
                yield from pause(15)
            yield from pause(3)
        report["统计"][name] = {"次数": len(samples),
                              "就绪P95毫秒": round(sorted(samples)[math.ceil(0.95*len(samples))-1], 3),
                              "最长帧毫秒": max(r["最长帧毫秒"] for r in report["切站"] if r["分组"] == name)}
        save()
    warp("X05", "X01")
    warp("X01", "X05")
    yield from pause(20)
    if not ready("X05"):
        raise RuntimeError("同帧切换未保留最后选择的 X05")
    warp("X05", "G07")
    warp("X05", "X01")
    yield from pause(20)
    if not ready("X01"):
        raise RuntimeError("同帧跨图后选回本图，目标被未完成的跃迁覆盖")
    report["连点保留最后选择"] = True
    # 经过无星表的涡状星系，再用第三站挤出旧网格，检查无叠影且重新进入能复原。
    for target in ("X02", "X05", "X03", "X01"):
        warp("X01", target)
        yield from pause(8)
        if not ready(target):
            raise RuntimeError(f"{target} 隐藏、淘汰或重建星层失败")
    report["无星表和缓存淘汰"] = True
    report["通过"] = True


def tick(_):
    try:
        next(sequence)
        return
    except StopIteration:
        pass
    except Exception:
        report["错误"] = traceback.format_exc()
        ue.log_error(report["错误"])
    save()
    ue.unregister_slate_post_tick_callback(builtins.ark_star_test)
    pc = controller("X01") or controller("G07")
    ue.SystemLibrary.execute_console_command(pc, "quit", pc)


sequence = run()
builtins.ark_star_test = ue.register_slate_post_tick_callback(tick)
