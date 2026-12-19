"""通过实际摇杆和朝向进入悬海城个人舱，供路线、拍摄和重启用例共用。"""
import math
import time
import unreal as ue


def walk_to(pawn, x, y):
    start = time.monotonic()
    while time.monotonic() - start < 90:
        current = pawn.get_actor_location()
        dx = x - current.x / 100
        dy = y - current.y / 100
        distance = math.hypot(dx, dy)
        if distance < .12:
            pawn.set_move_stick_input(ue.Vector2D(0, 0))
            yield
            return
        view = pawn.get_actor_rotation()
        heading = math.degrees(math.atan2(dy, dx))
        pawn.add_orbit_or_look_input((heading - view.yaw + 180) % 360 - 180, -view.pitch)
        pawn.set_move_stick_input(ue.Vector2D(0, min(1, distance*3)))
        yield
    pawn.set_move_stick_input(ue.Vector2D(0, 0))
    raise RuntimeError(f"行走未到达 {x}, {y}，最后位置 {current}")


def approach_home(pawn, walk):
    # 先沿广场内侧避开早餐亭，从门前直行。门扇开启时的碰撞由游戏控制。
    if "悬海城" not in pawn.deck_name():
        raise RuntimeError("未在悬海城街面")
    yield from walk(20, -9)
    yield from walk(20, -20.48)
    yield from walk(20, -24.43)
    if "个人舱" not in pawn.deck_name() or pawn.cabin_action() != "更换照片":
        raise RuntimeError("未走入悬海城住宅或选片入口失效")
    view = pawn.get_actor_rotation()
    pawn.add_orbit_or_look_input((-90 - view.yaw + 180) % 360 - 180, -view.pitch)
    yield
