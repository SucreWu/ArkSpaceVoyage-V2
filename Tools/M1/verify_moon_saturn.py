"""在游戏世界通过玩家控件验收月球、土星航线，并保存各阶段画面。"""

import builtins
import json
import math
import os
import time
import traceback
from pathlib import Path

import unreal as ue


OUT = Path(os.environ["ARK_TOUR_REPORT"])
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
ARCHIVE = SAVED / "StarStele" / "Archive.json"
RESULT = {"checks": [], "shots": []}


def current(name):
    world = ue.find_object(None, f"/Game/Voyage/Maps/{name}.{name}")
    if world:
        pc = ue.GameplayStatics.get_player_controller(world, 0)
        pawn = ue.GameplayStatics.get_player_pawn(world, 0)
        if pc and pawn:
            return world, pc, pawn
    return None


def wait_for(test, title, timeout=60):
    start = time.monotonic()
    while not test():
        if time.monotonic() - start > timeout:
            raise AssertionError(title)
        yield


def delay(seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        yield


def check(title, passed):
    if not passed:
        raise AssertionError(title)
    RESULT["checks"].append(title)
    ue.log("航行验收通过：" + title)


def snapshot(world, pc, label):
    # 先让上一帧的玩家快门写盘，再申请带界面的验收截图。
    yield from delay(0.3)
    path = OUT / (label + ".png")
    previous = set(OUT.glob(label + "*.png"))
    ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{path.as_posix()}"', pc)
    def captured():
        return next((item for item in set(OUT.glob(label + "*.png")) - previous
                     if item.stat().st_size > 1000), None)
    yield from wait_for(captured, f"验收截图未保存 {label}", 30)
    RESULT["shots"].append(captured().name)
    yield from delay(0.4)


def album():
    return json.loads(ARCHIVE.read_text(encoding="utf-8-sig"))


def take_photo(pawn):
    previous = len(album()["photos"]) if ARCHIVE.exists() else 0
    images = set((SAVED / "Screenshots").glob("ArkPhoto_*.png"))
    pawn.capture_shutter_photo()
    yield from wait_for(lambda: ARCHIVE.exists() and len(album()["photos"]) == previous + 1, "快门未新增照片", 8)
    yield from wait_for(lambda: any(path.stat().st_size > 1000 for path in
                                  set((SAVED / "Screenshots").glob("ArkPhoto_*.png")) - images),
                        "玩家照片未写入截图目录", 10)


def fly_probe_to(world, pawn, name):
    target = ue.GameplayStatics.get_all_actors_with_tag(world, name)[0].get_actor_location()
    start = time.monotonic()
    # 冰门的实际判定半径为 55 厘米，摄影站附近用真实快门校验材质和拍摄距离。
    tolerance = {"GateEnter": 30, "GateExit": 30, "PhotoStation": 25}.get(name, 6)
    while True:
        delta = target - pawn.get_actor_location()
        distance = delta.length()
        if distance <= tolerance:
            break
        if time.monotonic() - start > 90:
            raise AssertionError(f"观察机无法通过 {name}，当前位置 {pawn.get_actor_location()}，剩余 {distance:.1f} 厘米")
        yaw = math.radians(pawn.get_actor_rotation().yaw)
        scale = max(75, delta.length())
        pawn.set_move_stick_input(ue.Vector2D(
            (-delta.x * math.sin(yaw) + delta.y * math.cos(yaw)) / scale,
            (delta.x * math.cos(yaw) + delta.y * math.sin(yaw)) / scale))
        pawn.set_altitude_input(delta.z / scale)
        yield
    ue.log(f"观察机抵达 {name}，与航点相距 {distance:.1f} 厘米")
    pawn.trigger_emergency_brake()
    yield


def run():
    # 单独的用户目录避免试拍和通关污染玩家存档。
    if not SAVED.resolve().is_relative_to(OUT.resolve()) or ARCHIVE.exists():
        raise RuntimeError("请使用位于本次报告目录内的全新 -UserDir")
    yield from wait_for(lambda: current("E04_Mooring"), "母港未加载")
    world, pc, pawn = current("E04_Mooring")
    check("母港首个主动作指向月球", "月球" in pc.get_voyage_action_label())
    yield from snapshot(world, pc, "01_母港")
    pc.activate_voyage_action()
    yield from wait_for(lambda: current("SolarSystem_Cruise"), "月球巡航图未加载")
    world, pc, pawn = current("SolarSystem_Cruise")
    check("月球从固定观测点自动起步", pawn.has_local_tour() and pawn.is_local_tour_cruising())
    yield from wait_for(lambda: pawn.get_tour_progress() > 0.15, "月球无实际航程")
    pc.activate_voyage_action()
    frozen = pawn.get_tour_ship_location()
    yield from delay(0.7)
    check("暂停后月舰悬停", (pawn.get_tour_ship_location() - frozen).length() < 1.0)
    pc.activate_voyage_action()
    yield from wait_for(lambda: not pawn.is_local_tour_cruising(), "月球未抵达泊位")
    pc.activate_voyage_action()
    yield from wait_for(lambda: current("E06_Ridge"), "月球泊位未交接观察机")
    world, pc, pawn = current("E06_Ridge")
    yield from take_photo(pawn)
    yield from wait_for(ARCHIVE.exists, "首张普通照缺失")
    check("岩棱遮住地球时普通照可收藏且未通关", not album()["photos"][0]["passed"])
    start = pawn.get_actor_location()
    pawn.set_move_stick_input(ue.Vector2D(-1.0, 0.0))
    yield from wait_for(lambda: (pawn.get_actor_location() - start).length() > 387, "观察机无法沿岩棱横移")
    pawn.trigger_emergency_brake()
    pawn.set_move_stick_input(ue.Vector2D(0.0, 0.0))
    yield from delay(0.3)
    yield from take_photo(pawn)
    check("露出地球后第二张照片完成课题", album()["photos"][0]["passed"])
    check("月面首拍后主动作指向土星", "土星" in pc.get_voyage_action_label())
    yield from snapshot(world, pc, "02_月面首拍")
    pc.activate_voyage_action()
    yield from wait_for(lambda: current("SolarSystem_Cruise"), "土星巡航图未加载")
    world, pc, pawn = current("SolarSystem_Cruise")
    pc.activate_voyage_action()
    yield from delay(3.0)
    yield from snapshot(world, pc, "03_土星环外")
    pc.activate_voyage_action()
    origin = pawn.get_tour_ship_location()
    yield from take_photo(pawn)
    check("初到环外拍照不冒领发现", not album()["photos"][0].get("ring_discovery", False))
    yield from wait_for(lambda: pawn.get_tour_progress() > 0.23, "土星航线未前进")
    check("月舰船位真实前进", (pawn.get_tour_ship_location() - origin).length() > 1000)
    pc.set_star_map_open(True)
    here = pawn.get_tour_ship_location()
    yield from delay(0.5)
    check("查看星图时月舰停稳", (pawn.get_tour_ship_location() - here).length() < 1.0)
    pc.set_star_map_open(False)
    check("只关闭星图可恢复原先巡航", pawn.is_local_tour_cruising())
    pawn.set_move_stick_input(ue.Vector2D(0.7, 0.3))
    before = pawn.get_tour_ship_location()
    yield from delay(0.6)
    check("偏航接管能开动月舰", not pawn.is_local_tour_cruising() and
          (pawn.get_tour_ship_location() - before).length() > 100)
    pawn.set_move_stick_input(ue.Vector2D(0.0, 0.0))
    yield from delay(0.95)
    hover = pawn.get_tour_ship_location()
    yield from delay(0.4)
    check("松杆后位置稳定并提供续飞", (pawn.get_tour_ship_location() - hover).length() < 5
          and "续飞" in pc.get_voyage_action_label())
    yield from take_photo(pawn)
    yield from snapshot(world, pc, "04_土星悬停")
    pc.activate_voyage_action()
    check("续飞当帧没有传送回起点", (pawn.get_tour_ship_location() - hover).length() < 5)
    yield from wait_for(lambda: pawn.get_tour_progress() >= 0.80, "偏离后未接回前方航线")
    pc.activate_voyage_action()
    check("环面观景区可停船", not pawn.is_local_tour_cruising())
    pawn.add_orbit_or_look_input(100, 0)
    yield from delay(0.6)
    check("回望时近环地标不在取景框", not pawn.is_tour_discovery_in_frame())
    yield from take_photo(pawn)
    check("即使舰位正确，拍向别处仍只收藏普通照", not album()["photos"][0].get("ring_discovery", False))
    pawn.add_orbit_or_look_input(-100, 0)
    yield from delay(0.6)
    # 按实际右手拖动调整观察角，记录可完成取景的方向。
    if not pawn.is_tour_discovery_in_frame():
        last_yaw = last_pitch = 0
        for pitch in (-16, -32, 0, 16, -48):
            for yaw in (0, -12, 12, -28, 28, -48, 48):
                pawn.add_orbit_or_look_input(yaw - last_yaw, pitch - last_pitch)
                last_yaw, last_pitch = yaw, pitch
                yield from delay(0.35)
                if pawn.is_tour_discovery_in_frame():
                    break
            if pawn.is_tour_discovery_in_frame():
                break
    check("实体进入观景区后能从跟舰镜头对准卡西尼缝", pawn.is_tour_discovery_in_frame())
    yield from take_photo(pawn)
    check("土星发现照独立于冰群通关", album()["photos"][0].get("ring_discovery", False)
          and album()["saturn_ring_discovered"] and not album()["photos"][0]["passed"])
    yield from snapshot(world, pc, "05_土星近环")
    pc.activate_voyage_action()
    yield from wait_for(lambda: pc.get_voyage_action_label() == "放出观察机" and
                        pawn.get_tour_progress() >= 0.999, "土星未抵达泊位")
    check("土星巡航抵达环外泊位，可放出观察机", True)
    check("拍照未跳过 K09 任务", 2 not in album()["completed"])
    pc.replay_archive_photo(2)
    yield from delay(0.35)
    check("本地旧照可回到偏航船位并悬停", (pawn.get_tour_ship_location() - hover).length() < 5
          and not pawn.is_local_tour_cruising())
    pc.activate_voyage_action()
    yield from wait_for(lambda: not pawn.is_local_tour_cruising(), "复拍后无法再抵达")
    pc.activate_voyage_action()
    yield from wait_for(lambda: current("K09_IceField"), "从土星泊位无法进入冰群")
    check("土星泊位交接至冰群观察机", True)
    world, pc, pawn = current("K09_IceField")
    yield from snapshot(world, pc, "06_土星冰群")
    for point in ("LineUp", "GateEnter", "GateMid", "GateExit", "PhotoStation"):
        yield from fly_probe_to(world, pawn, point)
        if point == "GateEnter":
            yield from delay(0.5)
            yield from take_photo(pawn)
            check("停在入口不能完成双门", not album()["photos"][0]["passed"]
                  and "尚未依序" in album()["photos"][0]["summary"])
    pawn.add_orbit_or_look_input(-125, 0)
    yield from delay(0.4)
    yield from take_photo(pawn)
    check("过完双门后，拍向别处仍不能完成冰群课题", not album()["photos"][0]["passed"]
          and "尚未依序" not in album()["photos"][0]["summary"])
    fracture = ue.GameplayStatics.get_all_actors_with_tag(world, "K09_Fracture")[0]
    station = ue.GameplayStatics.get_all_actors_with_tag(world, "PhotoStation")[0]
    direction = station.get_actor_location() + fracture.get_actor_forward_vector() * 270 - pawn.get_actor_location()
    yaw = math.degrees(math.atan2(direction.y, direction.x))
    pitch = math.degrees(math.atan2(direction.z, math.hypot(direction.x, direction.y)))
    current_aim = pawn.get_actor_rotation()
    pawn.add_orbit_or_look_input(yaw - current_aim.yaw, pitch - current_aim.pitch)
    yield from delay(0.4)
    yield from take_photo(pawn)
    check("过双门后拍到裂冰断面才能完成土星课题", album()["photos"][0]["passed"]
          and 2 in album()["completed"])
    yield from snapshot(world, pc, "07_裂冰取证")


def tick(_):
    try:
        next(procedure)
        return
    except StopIteration:
        RESULT["passed"] = True
    except Exception:
        RESULT["passed"] = False
        RESULT["error"] = traceback.format_exc()
    (OUT / "result.json").write_text(json.dumps(RESULT, ensure_ascii=False, indent=2), encoding="utf-8")
    ue.unregister_slate_post_tick_callback(builtins.ark_tour_verification)
    for name in ("K09_IceField", "SolarSystem_Cruise", "E06_Ridge", "E04_Mooring"):
        state = current(name)
        if state:
            ue.SystemLibrary.execute_console_command(state[0], "quit", state[1])
            break


procedure = run()
builtins.ark_tour_verification = ue.register_slate_post_tick_callback(tick)
