"""从独立用户目录运行银河与河外航线，记录各段实拍并回归暂停、续飞和星碑复拍。"""
import builtins
import gc
import json
import os
import shutil
import traceback
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
out = (PROJECT / os.environ["ARK_VIS_DIR"]).resolve()
root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve()
sector = os.environ["ARK_VIS_PASS"]
galactic = sector == "G"
level = "Galactic_Cruise" if galactic else "Extragalactic_Cruise"
world = ue.find_object(None, f"/Game/Voyage/Maps/{level}.{level}")
pc = ue.GameplayStatics.get_player_controller(world, 0)
pawn = pc.get_controlled_pawn()
warp = pc.warp_to_galactic_body if galactic else pc.warp_to_extragalactic_body
bodies = list(ue.ArkGalacticBody if galactic else ue.ArkExtragalacticBody)
clips = os.getenv("ARK_PASSAGE_CLIP", "").split(",")
inspect = os.getenv("ARK_PASSAGE_INSPECT") == "1"
highlights = os.getenv("ARK_PASSAGE_HIGHLIGHTS") == "1"
full = os.getenv("ARK_PASSAGE_CHECK") == "1"
repeat = os.getenv("ARK_PASSAGE_REPEAT", "").split(",")
report = {"检查": [], "画面": {}, "转速": {}}
stations = {4:"飞向梯形四星", 5:"穿行星云丝束", 6:"穿越蓝色内腔", 7:"飞越星海", 8:"穿过柱间峡谷"} if galactic else {
    1:"穿越旋臂", 2:"飞向伴星系", 3:"掠过尘带", 4:"穿过星系风", 5:"查看蜘蛛星云", 6:"查看双核", 7:"斜穿暗带"}


def save():
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check(name, ok):
    if not ok:
        raise RuntimeError(name)
    report["检查"].append(name)


def pause(ticks):
    for _ in range(ticks):
        yield


def xyz(point):
    return [point.x, point.y, point.z]


def shot(name, ui=False):
    camera = pawn.get_actor_rotation()
    report["画面"][name] = [pawn.get_tour_progress(), xyz(pawn.get_tour_ship_location()),
                         xyz(pawn.get_actor_location()), camera.yaw, camera.pitch, pc.get_voyage_action_label()]
    path = (out / f"{name}_.png").as_posix()
    hud = "ShowUI " if ui else ""
    ue.SystemLibrary.execute_console_command(world, f'Shot {hud}filename="{path}"', pc)
    yield


def start(code):
    if code in ("X05","X06"):
        pawn.begin_deep_tour()
    else:
        pc.activate_voyage_action()
    check(code+" 起航", pawn.is_local_tour_cruising() and pc.get_voyage_action_label()=="暂停航行")


def exercise(code):
    start(code)
    yield from pause(75)
    pc.activate_voyage_action()
    pos = pawn.get_tour_ship_location()
    progress = pawn.get_tour_progress()
    yield from pause(15)
    check(code+" 暂停保留进度", (pos-pawn.get_tour_ship_location()).length()<1 and progress==pawn.get_tour_progress())
    pc.activate_voyage_action()
    yield from pause(42)
    check(code+" 续飞", pawn.get_tour_progress()>progress)
    pawn.set_move_stick_input(ue.Vector2D(1,0))
    yield from pause(22)
    pawn.set_move_stick_input(ue.Vector2D(0,0))
    yield from pause(23)
    check(code+" 手动松开悬停",pc.get_voyage_action_label()=="续飞")
    yield from shot(code+"_hold", True)
    pc.activate_voyage_action()
    yield from pause(48)
    check(code+" 重新汇入",pawn.is_local_tour_cruising())
    pawn.add_orbit_or_look_input(12, -9)
    pawn.reset_active_view_to_initial()
    yield from pause(14)
    check(code+" 恢复跟舰",pawn.has_local_tour() and (pawn.get_actor_location()-pawn.get_tour_ship_location()).length()<250000)
    pc.activate_voyage_action()
    yield from pause(6)
    pos = pawn.get_tour_ship_location()
    camera = pawn.get_actor_location()
    pawn.capture_shutter_photo()
    yield from pause(36)
    other = bodies[0] if galactic else bodies[-1]
    warp(other)
    yield from pause(15)
    check(code+" 切站清除航线",not pawn.has_local_tour())
    pc.replay_archive_photo(0)
    yield from pause(25)
    check(code+" 复拍舰位和视角", (pos-pawn.get_tour_ship_location()).length()<100 and
          (camera-pawn.get_actor_location()).length()<100 and pc.get_voyage_action_label()=="续飞")
    pc.activate_voyage_action()
    yield from pause(15)
    check(code+" 复拍后可续飞",pawn.is_local_tour_cruising())
    warp(other)
    yield from pause(12)
    check(code+" 航行中切站清除航线",not pawn.has_local_tour())


def run():
    check("独立存档", out in root.parents and not (root/"StarStele/Archive.json").exists())
    yield from pause(110)
    # 先访问新增材质，避免把编辑器首次编译中的画面当作正式机位。
    for idx in stations:
        warp(bodies[idx-1])
        yield from pause(25)
    yield from pause(90)
    if inspect:
        for i, body in enumerate(bodies, 1):
            code = f"{sector}{9 if not galactic and i == 8 else i:02d}"
            warp(body)
            yield from pause(42)
            yield from shot(code+"_a")
            if code == "G02":
                continue
            pawn.set_move_stick_input(ue.Vector2D(0,1))
            yield from pause(90)
            pawn.set_move_stick_input(ue.Vector2D(0,0))
            yield from pause(26)
            yield from shot(code+"_stop")
        save()
    aliases = {}
    for idx, action in stations.items():
        code = f"{sector}{idx:02d}"
        warp(bodies[idx-1])
        yield from pause(42)
        check(code+" 观测入口", pc.get_voyage_action_label()==action)
        yield from shot(code+"_wide")
        yield from shot(code+"_entry", True)
        start(code)
        first = pawn.get_tour_ship_location()
        prev = pawn.get_actor_rotation()
        peak = 0
        step = 0
        clip_frame = 0
        for frame in range(650):
            t = pawn.get_tour_progress()
            cur = pawn.get_actor_rotation()
            peak = max(peak, abs((cur.yaw-prev.yaw+180)%360-180), abs(cur.pitch-prev.pitch))
            prev = cur
            key = step <= 10 and t+0.00002 >= step*0.1
            if key:
                name = f"{code}_k{step:02d}"
                step += 1
            if (code in clips or "*" in clips) and (not highlights or 0.39 <= t < 0.64):
                label = f"{code}_p{clip_frame:03d}"
                clip_frame += 1
                yield from shot(label)
                if key:
                    report["画面"][name] = report["画面"][label]
                    aliases[name] = label
            elif key:
                yield from shot(name)
            else:
                yield
            if t>=1:
                break
        report["转速"][code] = round(peak,4)
        check(code+" 到站",t>=1 and not pawn.is_local_tour_cruising() and pc.get_voyage_action_label().startswith("返回"))
        check(code+" 舰位发生变化",(first-pawn.get_tour_ship_location()).length()>200000)
        yield from shot(code+"_end",True)
        pc.activate_voyage_action()
        yield from pause(15)
        check(code+" 返回全景",not pawn.has_local_tour() and pc.get_voyage_action_label()==action)
        yield from shot(code+"_return")
        save()
    for idx in stations:
        if full or f"{sector}{idx:02d}" in repeat:
            warp(bodies[idx-1])
            yield from pause(20)
            yield from exercise(f"{sector}{idx:02d}")
            save()
    yield from pause(20)
    for name, label in aliases.items():
        shutil.copyfile(out/f"{label}_00000.png", out/f"{name}_00000.png")
    for k in report["画面"]:
        if not (out/f"{k}_00000.png").is_file():
            raise RuntimeError("缺少实拍帧 "+k)
    log = out/"run.log"
    if log.is_file():
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "Failed to compile Material" in line and "/Voyage/" in line.replace("\\", "/"):
                raise RuntimeError("游戏材质未通过编译，实拍无效 " + line)
    report["通过"] = True


def tick(_):
    global runner, world, pc, pawn, warp
    try:
        next(runner)
        return
    except StopIteration:
        pass
    except Exception:
        report["错误"] = traceback.format_exc()
        ue.log_error(report["错误"])
    try:
        save()
    finally:
        # 在关卡仍然有效时释放绑定方法、枚举和对象包装，避免留到编辑器卸载 Python 时清理。
        ue.unregister_slate_post_tick_callback(builtins.paths_test)
        del builtins.paths_test
        runner.close()
        runner = warp = pawn = None
        bodies.clear()
        gc.collect()
        ue.SystemLibrary.execute_console_command(world, "quit", pc)
        pc = world = None


runner = run()
builtins.paths_test = ue.register_slate_post_tick_callback(tick)
