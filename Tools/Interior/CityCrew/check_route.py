"""在移动预览中用正式行走、交互和关卡采样接口核实客梯及双人的同步轨迹。"""
import importlib.util
import math
import os
from pathlib import Path
import unreal as ue

path = Path(os.environ["ROOM_KIT"]) / "check_rooms.py"
spec = importlib.util.spec_from_file_location("cabin_checks", path)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
baseline = os.environ.get("CREW_BASELINE") == "1"


def inspect_people():
    pieces = {}
    for obj in ue.GameplayStatics.get_all_actors_of_class(c.world, ue.Actor):
        for comp in obj.get_components_by_class(ue.MeshComponent):
            for tag in comp.get_editor_property("component_tags"):
                if str(tag) in ("Clerk", "Guest", "Bag"):
                    assert str(tag) not in pieces
                    pieces[str(tag)] = comp
    c.check("摊主、客人和纸袋各有一件", set(pieces) == {"Clerk","Guest","Bag"})
    return pieces


def sample_cycle(parts, bones, target):
    for _ in range(290):
        coordinates = [parts["Bag"].get_world_location().to_tuple()]
        for name, keys in bones.items():
            for key in keys:
                coordinates.append(parts[name].get_socket_location(key).to_tuple())
        target.append([c.clock(), *coordinates])
        yield


def test_breakfast():
    parts = inspect_people()
    people = ["Clerk", "Guest"]
    cls = ue.SkeletalMeshComponent if baseline else ue.PoseableMeshComponent
    for name in people:
        c.check(name + "的角色组件", isinstance(parts[name], cls))
    yield from c.walk(14.07, -9.)
    yield from c.walk(14.07, -13.22)
    c.aim(-25., -9.)
    yield from c.shot("Kiosk")
    c.aim(-25., -9.)
    yield from c.rest(.25)
    result = c.result
    result["采样"] = []
    result["检查骨骼"] = bones = {"Clerk":["Head","Index","Thumb","Palm_Pinch","Palm_Rest"],
                                    "Guest":["Head","Palm_Base","Palm_Side"]}
    yield from sample_cycle(parts, bones, result["采样"])
    # 另一只手固定在台面上，检查漂移上限。递袋手和取餐双手必须完成整段移动。
    for k, name in enumerate(["纸袋", *(bone for group in bones.values() for bone in group)], 1):
        delta = max(math.dist(frame[k], result["采样"][0][k]) for frame in result["采样"])
        if name == "Palm_Rest":
            c.check("摊主支撑手漂移不超过零点二毫米", delta < .02)
        else:
            c.check(name + "完成动作", delta > (2.5 if name == "Head" else 25.))
    for n in range(4):
        yield from c.shot("Action" + str(n), False)
        yield from c.rest(2.36)
    c.save()


def test_port():
    for sign in (-1, 1):
        label = "左" if sign == 1 else "右"
        before = yield from c.travel(ue.ArkCabinStop.ANNEX, "战术值班室")
        for x,y,yaw,tag,enabled in [(-4.64,.0,180,"Far",False),(-5.76,.68,0,"Away",False),
                                   (-5.76,.68,180,"Front",True),(-6.65,2.36,158,"Side",False),
                                   (-6.65,1.8,145,"Wall",False),(-6.65,1.8,-145,"Panel",True)]:
            yield from c.walk(x,y*sign)
            c.aim(yaw*sign)
            yield
            expected = enabled and not baseline
            name = tag + ("L" if sign == 1 else "R")
            c.result.setdefault("客梯",{})[name] = dict(c.record(), 提示=c.pawn.cabin_tip())
            c.check(label + "侧客梯操作匹配位置与面向 " + tag, (c.pawn.cabin_action()=="返回悬海城") == expected)
            if enabled or tag == "Wall":
                yield from c.shot(name)
        if baseline:
            yield from c.walk(-6.71, 0.)
        c.pawn.use_cabin()
        yield from c.returned(before)
        c.check(label+"侧完成返程", "悬海城" in c.pawn.deck_name())
        actions = inspect_people()
        # 递袋动作中有保持段，不能仅取两个瞬时点判断。返程后再观察完整的十二秒循环。
        trajectory = c.result.setdefault("返程轨迹", {})[label] = []
        keys = {"Clerk":["Index"], "Guest":["Palm_Base"]}
        yield from sample_cycle(actions, keys, trajectory)
        for unit,name in enumerate(["纸袋", "摊主", "客人"],1):
            points = [frame[unit] for frame in trajectory]
            span = max(math.dist(p, points[0]) for p in points)
            c.check(label+"侧返程后"+name+"完成下一次交接", span > 12 and math.dist(points[0],points[288]) < .002)


def run():
    yield from c.wait(c.ready, "母港")
    yield from c.rest(1.55)
    yield from c.enter()
    if os.getenv("CREW_CASE") != "port":
        yield from test_breakfast()
    if os.getenv("CREW_CASE") != "cast":
        yield from test_port()
    c.controller.toggle_boarding()
    yield from c.rest(.5)
    c.check("正常离舰", not c.pawn.is_aboard())


c.start(run())
