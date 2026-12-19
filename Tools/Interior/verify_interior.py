"""在 UE 移动预览中使用游戏输入走查，保存原始帧和检查结果。"""
import builtins
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent / "CityHome"))
from city_steps import approach_home, walk_to

OUT = Path(os.environ["ARK_CABIN_OUT"])
OUT.mkdir(exist_ok=True, parents=True)
report = {"checks": [], "positions": {}}
world = pc = pawn = None
samples = {}
phase = ""
last_tick = None
filming = os.getenv("ARK_CABIN_FILM") == "1"


def profile(name):
    global phase, last_tick
    phase = name
    last_tick = time.perf_counter()


def statistics(values):
    ordered = sorted(values)
    return {"frames": len(ordered), "p50_ms": ordered[len(ordered)//2],
            "p95_ms": ordered[math.ceil(len(ordered)*0.95)-1], "max_ms": max(ordered),
            "over_50": sum(v > 50 for v in ordered)}


def player_ready(level="E04_Mooring"):
    global world, pc, pawn
    world = ue.find_object(None, f"/Game/Voyage/Maps/{level}.{level}")
    if not world:
        return False
    pc = ue.GameplayStatics.get_player_controller(world, 0)
    pawn = ue.GameplayStatics.get_player_pawn(world, 0)
    return pawn and pc


def wait_for(fn, label):
    end = time.monotonic() + 75
    while not fn():
        if time.monotonic() > end:
            raise RuntimeError(label)
        yield


def settle(duration):
    at = ue.GameplayStatics.get_time_seconds(world) + duration
    yield from wait_for(lambda: ue.GameplayStatics.get_time_seconds(world) >= at, "等待场景超时")


def check(title, ok):
    if not ok:
        raise RuntimeError(title)
    report["checks"].append(title)
    ue.log("舰内走查通过 " + title)


def point():
    return tuple(round(v/100, 3) for v in pawn.get_actor_location().to_tuple())


def look(yaw, pitch=0):
    r = pawn.get_actor_rotation()
    pawn.add_orbit_or_look_input(yaw-r.yaw, pitch-r.pitch)


def walk(x, y):
    start = point()
    since = ue.GameplayStatics.get_time_seconds(world)
    yield from walk_to(pawn, x, y)
    report.setdefault("walks", []).append({
        "from": start, "to": point(), "deck": pawn.deck_name(),
        "seconds": round(ue.GameplayStatics.get_time_seconds(world)-since, 3)})


def to_door(annex):
    # 从上次访问的住宅或广场中线出发，沿树庭外侧直达专梯。
    along = 6 if annex else 30
    yield from walk(20, -9)
    yield from walk(20, 18)
    yield from walk(along, 18)
    yield from walk(along, 20)
    look(90)
    yield
    check("抵达对应客梯", pawn.cabin_action() == ("前往生态区" if annex else "前往机甲实验室"))


def lookout():
    yield from walk(6, -9)
    yield from walk(6, -34)
    check("步入观景梯", pawn.cabin_action() == "升至高台")
    pawn.use_cabin()
    yield from wait_for(lambda: "高台观景层" in pawn.deck_name(), "观景梯上行未到站")
    yield from walk(6, -30.56)
    yield from walk(3.1, -29)
    yield from walk(3.1, -25)
    look(31, 6)
    check("高台离梯可走，未误触换舱", abs(point()[2]-19.62) < .01 and "前往" not in pawn.cabin_action())
    yield from shot("02_高台观景层", True)
    yield from walk(3.1, -29)
    yield from walk(6, -30.56)
    yield from walk(6, -34)
    check("原梯能下行", pawn.cabin_action()=="下至街面")
    pawn.use_cabin()
    yield from wait_for(lambda: "悬海城" in pawn.deck_name(), "观景梯没有返回广场")
    yield from walk(6, -9)


def shot(name, ui=False):
    yield from settle(0.28)
    report["positions"][name] = point()
    flag = "ShowUI " if ui else ""
    ue.SystemLibrary.execute_console_command(world, f'Shot {flag}filename="{(OUT/name).as_posix()}.png"', pc)
    yield from wait_for(lambda: any(f.stat().st_size > 100 for f in OUT.glob(name+"*.png")), "画面未保存 "+name)


def clip(seconds, yaw, pitch, destination=None):
    """固定 24 帧步长，按游戏相机和摇杆连续取景，不参与性能统计。"""
    if not filming:
        return
    start = pawn.get_actor_rotation()
    turn = (yaw-start.yaw+180) % 360-180
    count = round(seconds*24)
    for i in range(count):
        t = (i+1)/count
        smooth = t*t*(3-2*t)
        heading = start.yaw + turn*smooth
        look(heading, start.pitch+(pitch-start.pitch)*smooth)
        if destination:
            x, y, _ = point()
            dx, dy = destination[0]-x, destination[1]-y
            a = math.radians(heading)
            u, v = math.cos(a), math.sin(a)
            k = 24/(3.65*(count-i))
            pawn.set_move_stick_input(ue.Vector2D((dy*u-dx*v)*k, (dx*u+dy*v)*k))
        frame = report.get("frames", 0)
        file = OUT / f"v{frame:05d}_.png"
        ue.SystemLibrary.execute_console_command(world, f'Shot filename="{file.as_posix()}"', pc)
        report["frames"] = frame+1
        yield
    pawn.set_move_stick_input(ue.Vector2D(0, 0))


def repeat_route():
    # 实际回调间隔含渲染、编辑器和脚本开销，固定步长只用于保持输入一致。
    yield from wait_for(player_ready, "母港未加载")
    yield from settle(2)
    profile("进舰")
    pc.toggle_boarding()
    yield from settle(1)
    check("重复路线从悬海城出发", "悬海城" in pawn.deck_name())
    yield from approach_home(pawn, walk)
    profile("轮换照片")
    for _ in range(15):
        pawn.use_cabin()
        yield
        yield
    profile("悬海城")
    yield from to_door(False)
    for i in range(20):
        for direction in ("下行", "上行"):
            profile(f"{direction}{i+1:02d}")
            look(90 if direction == "下行" else 180)
            yield
            pawn.use_cabin()
            yield from settle(1.65)
            expected = "机甲实验室" if direction == "下行" else "悬海城"
            check(f"客梯{direction}{i+1}", expected in pawn.deck_name()
                  and (pawn.cabin_action() == "暂停扫描" if direction == "下行" else not pawn.cabin_action()))
            if direction == "下行" and i == 0:
                profile("连续检视")
                for _ in range(10):
                    pawn.toggle_suit_view()
                    yield from settle(.54)
                    pawn.toggle_suit_view()
                    yield from settle(1.5)
                check("连续中断检视后归位", not pawn.inspecting_suit() and pawn.cabin_action() == "暂停扫描")
    profile("离舰")
    pc.toggle_boarding()
    yield from settle(1)
    check("压力测试离舰", not pawn.is_aboard())
    profile("")
    report["timings"] = {k: statistics(v) for k, v in samples.items()}
    for name in ("上行", "下行"):
        report["timings"][name+"后续单程最长帧"] = statistics(
            [max(samples[f"{name}{i:02d}"]) for i in range(2, 21)])
    (OUT/"frames.json").write_text(json.dumps(samples, ensure_ascii=False), encoding="utf-8")


def annex():
    yield from to_door(True)
    yield from shot("18_生态区专梯", True)
    check("找到生态区专梯", "前往生态区" in pawn.cabin_action())
    pawn.use_cabin()
    yield from settle(1.8)
    check("专梯抵达值班室", "战术值班室" in pawn.deck_name())
    yield from shot("19_战术值班室", True)
    yield from clip(2, 0, 0, (-2, 0))
    yield from walk(-2, 0)
    look(0)
    pawn.set_move_stick_input(ue.Vector2D(0, 1))
    yield from settle(1)
    pawn.set_move_stick_input(ue.Vector2D(0, 0))
    check("关闭的隔离门挡住玩家", -.7 < point()[0] < -.55 and "开启" in pawn.cabin_action())
    if filming:
        yield from walk(-2, 0)
        look(0)
        yield from settle(.1)
    pawn.use_cabin()
    yield from clip(1, 0, 0)
    yield from settle(1)
    yield from walk(0, 0)
    pawn.use_cabin()
    yield from settle(1)
    yield from walk(2, 0)
    check("门槛处防夹，能步行进入生态室", "独立生态室" in pawn.deck_name())
    look(0, 3)
    yield from shot("20_独立生态室")
    yield from clip(3, 12, 2, (9.8, 0))
    yield from walk(9.8, 0)
    look(-153, -3)
    yield from shot("21_水培架")
    yield from walk(2, 0)
    pawn.use_cabin()
    yield from settle(1)
    check("从生态室一侧也能关门", "开启" in pawn.cabin_action())
    pawn.use_cabin()
    yield from settle(1)
    yield from walk(-6.8, 0)
    check("走回专梯", "返回" in pawn.cabin_action())
    pawn.use_cabin()
    yield from settle(1.8)
    check("生态室回悬海城原客梯", "悬海城" in pawn.deck_name() and math.dist(point(), (6,20,1.62)) < .02)
    check("返回面向广场，不会连按再进", not pawn.cabin_action())
    yield from shot("22_生态区回广场", True)
    yield from walk(6, -9)


def cruises():
    start = pawn.get_tour_ship_location()
    pawn.set_move_stick_input(ue.Vector2D(.55, .7))
    yield from settle(.6)
    ship = pawn.get_tour_ship_location()
    check("母港手动推进", (ship-start).length() > 100)
    pc.toggle_boarding()
    yield from settle(.35)
    check("按住推进时进舰", pawn.is_aboard())
    pc.toggle_boarding()
    yield from settle(.75)
    check("离舰后不沿旧速度漂移", not pawn.is_aboard() and (pawn.get_tour_ship_location()-ship).length() < 1)
    # 观察四条已有航线，进舰后冻结实际舰位，离舰后必须能从同一位置续飞到终点。
    for code in ("S05", "S10", "G04", "G05"):
        solar = code.startswith("S")
        level = "SolarSystem_Cruise" if solar else "Galactic_Cruise"
        if solar:
            pc.warp_to_solar_body(list(ue.ArkSolarBody)[int(code[1:])-1])
        else:
            pc.warp_to_galactic_body(list(ue.ArkGalacticBody)[int(code[1:])-1])
        yield
        yield from wait_for(lambda: player_ready(level), code+"目的地图未加载")
        if not solar:
            pc.activate_voyage_action()
        yield from settle(2)
        check(code+"巡航起步", pawn.is_local_tour_cruising() and pawn.get_tour_progress() > 0)
        pos = pawn.get_tour_ship_location()
        t = pawn.get_tour_progress()
        pc.toggle_boarding()
        yield from settle(.7)
        check(code+"进舰停航并进入悬海城", pawn.is_aboard() and "悬海城" in pawn.deck_name() and not pawn.is_local_tour_cruising())
        pc.toggle_boarding()
        yield from settle(.5)
        check(code+"离舰保持舰位", not pawn.is_aboard() and pawn.get_tour_progress() == t
              and (pawn.get_tour_ship_location()-pos).length() < 1)
        pc.activate_voyage_action()
        yield from settle(2)
        check(code+"继续巡航", pawn.is_local_tour_cruising() and pawn.get_tour_progress() > t)
        yield from wait_for(lambda: pawn.get_tour_progress() >= 1 and not pawn.is_local_tour_cruising(), code+"巡航未抵达")
        yield from shot(code+"_抵达", True)
        check(code+"抵达终点", (pawn.get_tour_ship_location()-pos).length() > 100)
        if solar:
            pc.activate_voyage_action()
            check(code+"请求观察机出航", "出航" in pawn.get_tour_action_label())
            pc.warp_to_solar_body(list(ue.ArkSolarBody)[int(code[1:])-1])
            yield from settle(.4)
            check(code+"同帧选回本站可重新登舰", pawn.can_board() and "放出" in pawn.get_tour_action_label())


def run():
    yield from wait_for(player_ready, "母港未加载")
    yield from settle(1.6)
    # 固定时间步长下游戏秒快于实际编译速度，先让编辑器完成首次着色器预热。
    pawn.toggle_boarding()
    warm = time.monotonic() + 6.0
    yield from wait_for(lambda: time.monotonic() >= warm, "预热超时")
    pawn.toggle_boarding()
    yield from settle(0.5)
    yield from shot("00_母港", True)
    origin = pawn.get_actor_location()
    rot = pawn.get_actor_rotation()
    check("母港允许进舰", pawn.can_board())
    pawn.toggle_boarding()
    check("进舰直达悬海城广场", pawn.is_aboard() and "悬海城" in pawn.deck_name() and math.dist(point(),(3,-9,1.62)) < .02)
    yield from settle(2)
    yield from shot("01_悬海城入口", True)
    yield from shot("01b_悬海城")
    yield from lookout()
    yield from approach_home(pawn, walk)
    check("广场住宅的相框可以操作", pawn.cabin_action() == "更换照片")
    yield from shot("03_相框", True)
    pawn.use_cabin()
    yield from shot("04_换照片")
    yield from walk(20,-9)
    look(45, 6)
    check("出门仍是悬海城", "悬海城" in pawn.deck_name())
    yield from shot("05_住宅门外", True)
    yield from walk(3,-9)
    look(7, 10)
    yield from shot("06_街道界面", True)
    pawn.use_cabin()
    yield from clip(4.8, 10, 14)
    yield from settle(4.7)
    check("广场可切到星夜", pawn.cabin_action() == "启动日出")
    yield from shot("07_星夜")
    pawn.use_cabin()
    yield from to_door(False)
    yield from shot("08_实验室客梯", True)
    pawn.use_cabin()
    yield from settle(1.85)
    check("客梯抵达机甲实验室", "机甲实验室" in pawn.deck_name() and pawn.can_inspect_suit())
    yield from shot("09_实验室")
    yield from shot("10_实验室界面", True)
    pawn.toggle_suit_view()
    yield from clip(2., 0, 0)
    yield from settle(1.9)
    check("展开后允许近看", pawn.cabin_action() == "放大细节")
    yield from shot("11_重装检视", True)
    for name, angle in [("12_正面", 0.), ("13_侧面", -90.), ("14_背面", 180.)]:
        pawn.aim_suit(angle)
        yield from settle(1.5)
        yield from shot(name)
    pawn.toggle_suit_view()
    yield from wait_for(lambda: not pawn.inspecting_suit(), "旋转回正与托台收回超时")
    look(180)
    yield
    check("转向实验室入口", pawn.cabin_action() == "穿门回城")
    pawn.use_cabin()
    yield from settle(1.8)
    check("实验室原梯回广场", "悬海城" in pawn.deck_name() and math.dist(point(), (30,20,1.62)) < .02)
    yield from shot("15_回程", True)
    yield from walk(30, 18)
    yield from walk(20, 18)
    yield from approach_home(pawn, walk)
    check("从实验室回到悬海城个人舱", "个人舱" in pawn.deck_name())
    yield from shot("16b_归航照片")
    look(87, -3)
    yield from shot("16_回家", True)
    if os.getenv("ARK_CABIN_EXTRA") == "1":
        yield from annex()
        for visible in (True, False):
            pawn.set_move_stick_input(ue.Vector2D(0, 1))
            before = point()
            pc.set_fullscreen_mode(visible)
            yield from settle(.4)
            check(("进入" if visible else "退出")+"全屏清除移动输入", point() == before)
    pc.toggle_boarding()
    yield from settle(0.35)
    check("出舰恢复母港舰位和镜头", not pawn.is_aboard() and (origin-pawn.get_actor_location()).length()<1
          and abs(pawn.get_actor_rotation().yaw-rot.yaw)<0.05)
    yield from shot("17_返回母港", True)
    if os.getenv("ARK_CABIN_EXTRA") == "1":
        pc.set_star_map_open(True)
        pc.toggle_boarding()
        check("星图未关闭时禁止误入舱内", not pawn.is_aboard())
        pc.set_star_map_open(False)
        pc.toggle_boarding()
        yield from settle(.3)
        check("关闭星图后再次进入悬海城广场", pawn.is_aboard() and "悬海城" in pawn.deck_name())
        pc.toggle_boarding()
    if filming:
        check("连续帧完整", len(list(OUT.glob("v*.png"))) == report["frames"])
    if os.getenv("ARK_CABIN_CRUISE") == "1":
        yield from cruises()


def tick(_):
    global last_tick
    if phase:
        now = time.perf_counter()
        samples.setdefault(phase, []).append(round((now-last_tick)*1000, 3))
        last_tick = now
    try:
        next(steps)
        return
    except StopIteration:
        report["passed"] = True
    except Exception:
        report["passed"] = False
        report["error"] = traceback.format_exc()
        ue.log_error(report["error"])
    log = OUT / "run.log"
    if log.exists() and "Failed to compile Material /Game/Voyage/Interior/" in log.read_text(encoding="utf-8", errors="ignore"):
        report["passed"] = False
        report["material"] = "舰内材质编译失败"
    (OUT/"result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    ue.unregister_slate_post_tick_callback(builtins.ark_cabin_test)
    if world:
        ue.SystemLibrary.execute_console_command(world, "quit", pc)


steps = repeat_route() if os.getenv("ARK_CABIN_STRESS") == "1" else run()
builtins.ark_cabin_test = ue.register_slate_post_tick_callback(tick)
