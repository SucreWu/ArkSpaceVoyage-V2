"""从母港和土星的游戏入口验收月舰机位、朝向和实际推进材质，保留无界面画面。"""

import builtins
import json
import os
import time
import traceback
from pathlib import Path

import unreal as ue


OUT = Path(os.environ["ARK_SHIP_REPORT"])
FRAMES = OUT / "巡航帧"
RESULT = {"checks": [], "shots": [], "frames": []}
world = None
controller = None


def load_player(level):
    global world, controller
    candidate = ue.find_object(None, f"/Game/Voyage/Maps/{level}.{level}")
    if candidate:
        pc = ue.GameplayStatics.get_player_controller(candidate, 0)
        pawn = ue.GameplayStatics.get_player_pawn(candidate, 0)
        if pc and pawn:
            world, controller = candidate, pc
            return pawn
    return None


def wait_until(condition, title, timeout=90):
    start = time.monotonic()
    while not condition():
        if time.monotonic() - start > timeout:
            raise RuntimeError(title)
        yield


def settle(seconds):
    start = ue.GameplayStatics.get_time_seconds(world)
    yield from wait_until(lambda: ue.GameplayStatics.get_time_seconds(world) >= start + seconds, "画面未稳定")


def check(label, condition):
    if not condition:
        raise AssertionError(label)
    RESULT["checks"].append(label)
    ue.log("月舰验收通过：" + label)


def request_shot(path, hud=False):
    flag = "ShowUI " if hud else ""
    ue.SystemLibrary.execute_console_command(world, f'Shot {flag}filename="{path.as_posix()}"', controller)


def photo(label, hud=False):
    request_shot(OUT / (label + ".png"), hud)
    yield from wait_until(lambda: any(p.stat().st_size > 1000 for p in OUT.glob(label + "*.png")), label + "未写盘")
    RESULT["shots"].append(next(OUT.glob(label + "*.png")).name)


def direction_cosine(direction, axis):
    return (direction.x * axis.x + direction.y * axis.y + direction.z * axis.z) / direction.length()


def drive_part():
    for actor in ue.GameplayStatics.get_all_actors_with_tag(world, "E04_Moonship"):
        component = actor.get_component_by_class(ue.StaticMeshComponent)
        slots = [str(slot) for slot in component.get_material_slot_names()]
        for slot in ("M_LS_DriveCore", "MI_V7_EngineCore"):
            if slot in slots:
                return actor, component.get_material(slots.index(slot))
    raise RuntimeError("未找到推进器的发光材质槽")


def run():
    yield from wait_until(lambda: load_player("E04_Mooring"), "母港未加载")
    pawn = load_player("E04_Mooring")
    yield from settle(2)
    controller.set_fullscreen_mode(True)
    yield from settle(3)
    yield from photo("01_母港默认")
    hull, core = drive_part()
    layered = hull.actor_has_tag("Layer_Drive")
    if os.environ.get("ARK_EXPECT_LAYER_SHIP"):
        check("母港载入层界主舰", layered)
    parts = ue.GameplayStatics.get_all_actors_with_tag(world, "E04_Moonship")
    RESULT["mesh_parts"] = [part.static_mesh_component.static_mesh.get_name() for part in parts]
    if layered:
        check("上下主壳、对接口和主机已装配", {"Layer_Upper", "Layer_Lower", "Layer_Dock06", "Layer_Engines"}.issubset(RESULT["mesh_parts"]))
        check("层界主舰部件来自同一舰型", all(name.startswith("Layer_") for name in RESULT["mesh_parts"]))
    else:
        check("母港七件弯月舰已装配", len(parts) == 7)
    check("主推进器使用运行时材质", isinstance(core, ue.MaterialInstanceDynamic))
    RESULT["home_emission"] = core.get_scalar_parameter_value("EmissiveStrength")
    to_camera = pawn.get_actor_location() - hull.get_actor_location()
    camera_side = direction_cosine(to_camera, hull.get_actor_right_vector())
    if layered:
        check("母港默认从前舷看向观测甲板", camera_side < -0.4)
        pawn.set_inspect_distance_instant(90800, -58, -16.5)
        yield from settle(0.4)
        yield from photo("01a_母港右肩")
        pawn.set_inspect_distance_instant(105000, -124, -24)
        yield from settle(0.4)
        yield from photo("01b_母港另一前舷")
    else:
        check("母港默认机位从舰尾侧观察", camera_side > 0.42)
    # 同一艘舰在近距离观察，不改动舰体运动和材料。
    current_pitch = pawn.get_actor_rotation().pitch
    current_yaw = pawn.get_actor_rotation().yaw + 180
    pawn.set_inspect_distance_instant(81000, 76 if layered else current_yaw, -16 if layered else current_pitch)
    yield from settle(0.5)
    yield from photo("02_母港舰尾近景")
    if layered:
        # 沿原泊位轴线后退，再升高，检查移除站体和栈桥后是否残留碰撞。
        start = pawn.get_tour_ship_location()
        pawn.set_inspect_distance_instant(95000, 90, -16)
        yield from settle(0.3)
        pawn.set_move_stick_input(ue.Vector2D(0, -1))
        yield from settle(4.5)
        pawn.trigger_emergency_brake()
        clear = pawn.get_tour_ship_location()
        RESULT["undock_offset_cm"] = [clear.x - start.x, clear.y - start.y, clear.z - start.z]
        pawn.set_altitude_input(1)
        yield from settle(1)
        pawn.trigger_emergency_brake()
        RESULT["undock_climb_cm"] = pawn.get_tour_ship_location().z - clear.z
        if clear.y - start.y <= 27000:
            RESULT["undock_contacts"] = {}
            for part in parts:
                if not (part.actor_has_tag("Layer_Hull") or part.actor_has_tag("Layer_Dock06")):
                    continue
                component = part.static_mesh_component
                contacts = ue.SystemLibrary.component_overlap_actors(
                    component, component.get_world_transform(), [ue.ObjectTypeQuery.OBJECT_TYPE_QUERY1],
                    ue.Actor, parts)
                RESULT["undock_contacts"][component.static_mesh.get_name()] = [str(actor.tags) for actor in contacts or []]
        check("层界沿泊位轴线后退", clear.y - start.y > 27000)
        check("层界退泊后可以升高", RESULT["undock_climb_cm"] > 1000)
    pawn.reset_active_view_to_initial()
    controller.set_fullscreen_mode(False)
    controller.warp_to_solar_body(list(ue.ArkSolarBody)[9])
    yield from wait_until(lambda: load_player("SolarSystem_Cruise"), "太阳系未加载")
    pawn = load_player("SolarSystem_Cruise")
    hull, core = drive_part()
    if layered:
        check("土星航线使用同一款层界主舰", hull.actor_has_tag("Layer_Drive"))
    controller.set_fullscreen_mode(True)
    first = pawn.get_tour_ship_location()
    # 正常航行时每隔约 0.1 个游戏秒取一帧，由时间戳重建样片。
    FRAMES.mkdir(exist_ok=True)
    previous_frame = -1.0
    while pawn.is_local_tour_cruising() and pawn.get_tour_progress() < 0.94:
        t = ue.GameplayStatics.get_time_seconds(world)
        if t >= previous_frame + 0.098:
            index = len(RESULT["frames"])
            request_shot(FRAMES / f"frame{index:04d}.png")
            RESULT["frames"].append(t)
            previous_frame = t
        if "cruise_emission" not in RESULT and pawn.get_tour_progress() > 0.12:
            movement = pawn.get_tour_ship_location() - first
            RESULT["cruise_emission"] = core.get_scalar_parameter_value("EmissiveStrength")
            RESULT["stern_motion_dot"] = direction_cosine(movement, hull.get_actor_right_vector())
            check("舰首朝向实际飞行方向", RESULT["stern_motion_dot"] < -0.8)
        yield
    check("巡航中推进芯提亮", RESULT.get("cruise_emission", 0) > 1.5 * RESULT["home_emission"])
    pawn.suspend_local_tour()
    yield from settle(2)
    RESULT["hover_emission"] = core.get_scalar_parameter_value("EmissiveStrength")
    check("悬停时推进芯回落", RESULT["hover_emission"] < 0.6 * RESULT["cruise_emission"])
    yield from photo("03_土星环前")
    check("真实游戏画面序列全部落盘", len(list(FRAMES.glob("frame*.png"))) == len(RESULT["frames"]) and len(RESULT["frames"]) > 50)


def tick(_):
    try:
        next(steps)
        return
    except StopIteration:
        RESULT["passed"] = True
    except Exception:
        RESULT["passed"] = False
        RESULT["error"] = traceback.format_exc()
    (OUT / "result.json").write_text(json.dumps(RESULT, ensure_ascii=False, indent=2),encoding="utf-8")
    ue.unregister_slate_post_tick_callback(builtins.moonship_review)
    if world:
        ue.SystemLibrary.execute_console_command(world, "quit", controller)


steps = run()
builtins.moonship_review = ue.register_slate_post_tick_callback(tick)
