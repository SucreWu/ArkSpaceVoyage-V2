"""原游戏接入回归。使用玩家的控制器、行走和公开交互接口，不写相机位置或切换关卡。"""
import builtins
import json
import math
import os
import time
import traceback
from pathlib import Path

import unreal as ue


dest = Path(os.environ["ARK_REFIT_OUT"])
fps = int(os.environ["ARK_REFIT_FPS"])
mode = os.getenv("ROOM_VERIFY", "full")
result = {"检查": [], "机位": {}, "换乘": [], "模式": mode, "步长": fps}
world = controller = pawn = None


def save():
    (dest / "完成.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def ready():
    global world, controller, pawn
    world = ue.find_object(None, "/Game/Voyage/Maps/E04_Mooring.E04_Mooring")
    if world:
        controller = ue.GameplayStatics.get_player_controller(world, 0)
        pawn = ue.GameplayStatics.get_player_pawn(world, 0)
    return pawn is not None and controller is not None


def check(label, passed):
    if not passed:
        raise RuntimeError(label+" "+str(record()))
    result["检查"].append(label)
    ue.log("舱内走查通过 "+label)


def clock():
    return ue.GameplayStatics.get_time_seconds(world)


def wait(test, label, seconds=120):
    limit = time.monotonic() + seconds
    while not test():
        if time.monotonic() > limit:
            raise RuntimeError("等待超时 " + label)
        yield


def rest(seconds):
    end = clock() + seconds
    yield from wait(lambda: clock() >= end, "稳定画面")


def point():
    return [round(v / 100, 4) for v in pawn.get_actor_location().to_tuple()]


def aim(yaw, pitch=0):
    r = pawn.get_actor_rotation()
    pawn.add_orbit_or_look_input((yaw - r.yaw + 180) % 360 - 180, pitch - r.pitch)


def record():
    x, y, z = point()
    rot = pawn.get_actor_rotation()
    return {"足底米": [x, y, round(z - 1.62, 4)], "光心米": [x, y, z], "偏航度": round(rot.yaw, 3),
            "俯仰度": round(rot.pitch, 3), "舱段": pawn.deck_name(), "动作": pawn.cabin_action(),
            "场内秒": round(clock(), 4)}


def cmd(value):
    ue.SystemLibrary.execute_console_command(world, value, controller)


def shot(tag, ui=True):
    if mode == "stress" or mode == "wide" and tag not in ("Guide", "DisplayHUD", "FaceHUD", "LookoutHUD", "SuitHUD", "MedHUD", "GymHUD", "CommandHUD", "WatchHUD", "GardenHUD", "CityHUD"):
        return
    ue.AutomationLibrary.finish_loading_before_screenshot()
    yield from rest(.35)
    file = (dest / (tag + "_.png")).as_posix()
    cmd(f'Shot {"ShowUI " if ui else ""}filename="{file}"')
    yield from wait(lambda: any(f.stat().st_size > 200 for f in dest.glob(tag + "_*.png")), "保存原图 " + tag)
    result["机位"][tag] = dict(record(), 文件=next(dest.glob(tag + "_*.png")).name)
    save()


def walk(x, y):
    for _ in range(510):
        a, b, _ = point()
        distance = math.hypot(x - a, y - b)
        if distance < .015:
            pawn.set_move_stick_input(ue.Vector2D(0, 0))
            yield
            return
        aim(math.degrees(math.atan2(y - b, x - a)))
        pawn.set_move_stick_input(ue.Vector2D(0, min(1, distance * fps / 3.65 * .93)))
        yield
    raise RuntimeError(f"行走受阻 {point()} 目标 {x} {y}")


def enter():
    controller.toggle_boarding()
    yield from rest(.55)
    check("进入悬海城并落在 B 位", pawn.is_aboard() and "悬海城" in pawn.deck_name() and math.dist(point(), [3, -9, 1.62]) < .02)


def ride(action, target):
    check("当前可操作 " + action, pawn.cabin_action() == action)
    at = clock()
    start = time.perf_counter()
    before = record()
    pawn.use_cabin()
    yield
    check("换层中交互锁定", not pawn.cabin_action())
    yield from wait(lambda: target in pawn.deck_name(), "换层 " + target)
    if target == "悬海城":
        # 返城面向广场，不显示重复乘梯按钮。实际转动镜头验证控制权已交还。
        def can_turn():
            aim(90)
            return pawn.cabin_action() == ("前往生态区" if "D08" in before["舱段"] else "前往机甲实验室")
        check("返城时面向广场", abs(pawn.get_actor_rotation().yaw + 90.) < .1)
        yield from wait(can_turn, "客梯交还控制")
        yield
        aim(-90)
        yield
        check("背向梯厢没有重复操作", not pawn.cabin_action())
    else:
        yield from wait(lambda: pawn.cabin_action() == ("暂停扫描" if target=="机甲实验室" else "返回悬海城"), "客梯交还控制")
    result["换乘"].append({"起点": before, "终点": record(), "墙钟秒": round(time.perf_counter() - start, 4),
                         "固定步长秒": round(clock() - at, 4)})
    yield from rest(.42)


def collect():
    group = {}
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
        for comp in actor.get_components_by_class(ue.StaticMeshComponent):
            asset = comp.get_editor_property("static_mesh")
            if not asset or not asset.get_name().startswith(("SM_CR_", "SM_Hydro")):
                continue
            key = asset.get_name()
            if key in group:
                raise RuntimeError("场景中剩余重复装配 " + key)
            group[key] = comp
    return group


def inspect_kit(title):
    group = collect()
    counts = {}
    for name, comp in group.items():
        instanced = isinstance(comp, ue.HierarchicalInstancedStaticMeshComponent)
        counts[name] = comp.get_instance_count() if instanced else 1
    result.setdefault("装配", {})[title] = counts
    if title == "生态区":
        check("两张值班台和六架水培采用实例组件", counts["SM_CR_Rack"] == 6 and counts["SM_CR_Desk"] == 2)
        crops = [count for key, count in counts.items() if key.startswith("SM_Hydro")]
        check("三级生长期共一百八十株", sorted(crops) == [60, 60, 60])
        check("双开门和绿植在场", all("SM_CR_" + key in group for key in ["Pot", "GateL", "GateR", "Planet"]))
    elif title == "悬海观测室":
        check("观测室只有窗口、车组和独立舱体", counts=={"SM_CR_Vista":1,"SM_CR_Bay":1,"SM_CR_Tram":1})
    else:
        check(title + "共用短舱骨架且支路唯一", counts["SM_CR_Shell"] == 1 and "SM_CR_Annex" not in counts)
    save()
    return group


def face_same(before):
    after = record()
    return (math.dist(before["光心米"], after["光心米"]) < .019
            and abs((after["偏航度"]-before["偏航度"]+180) % 360-180) < .1
            and abs(after["俯仰度"] - before["俯仰度"]) < .1)


def travel(stop, label):
    before = record()
    start = time.perf_counter()
    pawn.toggle_cabin_guide()
    yield
    check("打开导航前往" + label, pawn.cabin_guide_open() and not pawn.cabin_action())
    check("接收目的地" + label, pawn.visit_cabin(stop))
    yield
    check("换乘时收起导航并拒绝重复点击", not pawn.cabin_guide_open() and not pawn.visit_cabin(stop))
    yield from wait(lambda: label in pawn.deck_name() and pawn.cabin_action(), label + "交还控制", 35)
    result["换乘"].append({"起点": before, "终点": record(), "墙钟秒": round(time.perf_counter()-start, 4)})
    yield from rest(.34)
    return before


def returned(before):
    yield from wait(lambda: before["舱段"] == pawn.deck_name(), "恢复出发舱段", 35)
    yield from rest(.96)
    check("回到原舱原位置与朝向", face_same(before) and not pawn.cabin_guide_open())


def push(yaw, duration):
    aim(yaw)
    yield
    pawn.set_move_stick_input(ue.Vector2D(0, 1))
    yield from rest(duration)
    pawn.set_move_stick_input(ue.Vector2D(0, 0))
    yield


def verify_motor(name, comp, pause, resume):
    def pose():
        loc = comp.get_world_location().to_tuple()
        rot = comp.get_world_rotation()
        return [round(v, 5) for v in [*loc, rot.yaw]]
    check(name + "启用设备按钮", pawn.cabin_action() == pause)
    a = pose()
    yield from rest(.27)
    b = pose()
    check(name + "设备模型在运动", math.dist(a, b) > .004)
    pawn.use_cabin()
    yield
    c = pose()
    yield from rest(.44)
    d = pose()
    check(name + "暂停期间模型保持原位", c == d and pawn.cabin_action() == resume)
    pawn.use_cabin()
    yield from rest(.27)
    e = pose()
    check(name + "恢复后模型继续运动", math.dist(d, e) > .004 and pawn.cabin_action() == pause)
    result.setdefault("设备变换", {})[name] = [a, b, c, d, e]


def inspect_suit(group):
    check("仅机甲实验室提供检视",pawn.can_inspect_suit() and not pawn.inspecting_suit())
    rig=group["SM_CR_Rig"]
    table=group["SM_CR_Turntable"]
    scan=group["SM_CR_Halo"]
    def angle():
        return rig.get_world_rotation().yaw
    def check_alignment(expected):
        check("机甲与托靴同轴", math.dist(rig.get_world_location().to_tuple(),table.get_world_location().to_tuple()) < .01
            and abs((table.get_world_rotation().yaw-angle()+180)%360-180)<.02)
        check("检视角度匹配", abs((angle()-expected+180)%360-180)<.1)
    def x():
        return rig.get_world_location().x
    before=record()
    pawn.use_cabin()
    yield
    old_z=scan.get_world_location().z
    check("从暂停状态进入检视", pawn.cabin_action()=="恢复扫描")
    pawn.toggle_suit_view()
    yield from rest(.27)
    check("扫描头先于托台向上避让", abs(x()-200.4)<.25 and scan.get_world_location().z>old_z)
    yield from rest(1.9)
    check("托台移出九十八点四厘米", abs(x()-102.)<.06 and abs(scan.get_world_location().z-234.4)<.01)
    check("检视可用且原有动作替换",pawn.inspecting_suit() and pawn.cabin_action()=="放大细节")
    check_alignment(-24)
    yield from shot("DisplayHUD")
    for tag,deg in [("Front",0),("Quarter",-38),("Side",-90),("Rear",180)]:
        pawn.aim_suit(deg)
        yield from rest(.87)
        check_alignment(deg)
        yield from shot("Pose"+tag,False)
    pawn.use_cabin()
    yield from rest(.5)
    check("近看对准胸盾和面罩", abs(point()[2]-1.68)<.01 and pawn.cabin_action()=="查看全身")
    yield from shot("Coolers")
    pawn.aim_suit(0.)
    yield from rest(1.16)
    yield from shot("FaceHUD")
    yield from shot("Face",False)
    pawn.add_orbit_or_look_input(18.,-88.)
    yield from rest(.53)
    check("检视拖动可旋转并俯看护腿",abs(angle())>25 and point()[2]<.585)
    yield from shot("LegsHUD")
    pawn.add_orbit_or_look_input(0.,89.)
    yield from rest(.51)
    check("上看有盔顶限位",1.75<point()[2]<1.8)
    yield from shot("Cheek",False)
    pawn.aim_suit(180.)
    yield from rest(1.17)
    pawn.toggle_suit_view()
    yield from rest(.41)
    check("先回正后收回", abs(x()-102.)<.06 and abs(angle())>48)
    yield from rest(2.74)
    check("检视后恢复暂停状态、位置和朝向", not pawn.inspecting_suit() and face_same(before) and pawn.cabin_action()=="恢复扫描")
    check_alignment(0)
    check("收起后检修架与扫描头复位", abs(x()-200.4)<.08 and abs(old_z-scan.get_world_location().z)<.06)
    pawn.use_cabin()
    yield from rest(.28)
    check("检视退出后可恢复扫描",pawn.cabin_action()=="暂停扫描")
    pawn.toggle_suit_view()
    yield from rest(.33)
    pawn.toggle_suit_view()
    yield from rest(.61)
    check("升起途中取消时能回到原处",not pawn.inspecting_suit() and face_same(before))


def stand_return():
    check("悬海城禁止误触托台", not pawn.can_inspect_suit())
    before=yield from travel(ue.ArkCabinStop.SUIT,"机甲实验室")
    group=inspect_kit("机甲实验室")
    yield from inspect_suit(group)
    pawn.toggle_suit_view()
    yield from rest(1.9)
    pawn.toggle_cabin_guide()
    yield from returned(before)
    check("检视直接回城释放专用镜头", not pawn.inspecting_suit() and not pawn.can_inspect_suit())
    before=yield from travel(ue.ArkCabinStop.SUIT,"机甲实验室")
    check("复用缓存时机甲归位",abs(collect()["SM_CR_Rig"].get_world_location().x-200.4)<.05 and not pawn.inspecting_suit())
    pawn.toggle_suit_view()
    yield from rest(.76)
    controller.toggle_boarding()
    yield from rest(.75)
    check("检视离舰恢复舱外控制", not pawn.is_aboard() and pawn.can_board() and not collect())


def small_room(code, label, device, pause, resume, line, block):
    stop = getattr(ue.ArkCabinStop, code.upper())
    before = yield from travel(stop, label)
    check(label + "入口光心正确", math.dist(point(), [-2.24, 0, 1.62]) < .02)
    group = inspect_kit(label)
    yield from shot(code + "HUD")
    yield from shot(code, False)
    if mode != "wide":
        yield from verify_motor(label, group["SM_CR_" + device], pause, resume)
        if code=="Suit":
            yield from inspect_suit(group)
        yield from walk(-1.76, line)
        yield from push(0, 1.6)
        check(label + "设备阻挡穿越", block - .09 < point()[0] < block + .005)
        yield from walk(-1.41, line)
        yield from walk(-1.41, .625)
        yield from walk(1.37, .625)
        aim(0)
        yield
        check(label + "沿过道可到回城门", pawn.cabin_action() == "穿门回城")
        if code == "Suit":
            yield from shot("Exit")
        pawn.use_cabin()
    else:
        pawn.toggle_cabin_guide()
    yield from returned(before)


def visit_annex():
    before = yield from travel(ue.ArkCabinStop.ANNEX, "值班室")
    group = inspect_kit("生态区")
    yield from shot("WatchHUD")
    yield from shot("Watch", False)
    a, b = group["SM_CR_GateL"], group["SM_CR_GateR"]
    gap = lambda: b.get_world_location().y - a.get_world_location().y
    closed = gap()
    yield from walk(-3.9, 0)
    aim(0, 4)
    yield from shot("Gate", False)
    yield from walk(-2., 0)
    check("靠近隔离门可手动开门", pawn.cabin_action() == "开启隔离门")
    yield from shot("GateHUD")
    yield from push(0, .74)
    check("关门后门框阻挡前进", -.63 < point()[0] <= -.56)
    yield from walk(-2.26, 0)
    aim(0)
    yield
    pawn.use_cabin()
    yield from rest(.84)
    check("两扇门实际滑开", gap() - closed > 273 and pawn.cabin_action() == "关闭隔离门")
    yield from shot("Open", False)
    yield from walk(0, 0)
    pawn.use_cabin()
    yield from rest(.9)
    check("停在门槛上保持开启", gap() - closed > 273 and not pawn.cabin_action())
    yield from walk(1.45, 0)
    aim(0, 1)
    yield from shot("GardenHUD")
    yield from shot("Garden", False)
    check("通过隔离门到达生态室", "独立生态室" in pawn.deck_name())
    if mode != "wide":
        yield from walk(2.5, .87)
        aim(90, -5)
        yield from shot("Trays", False)
        yield from push(90, .57)
        check("不穿过水培架", 1.49 < point()[1] < 1.575)
        yield from walk(2.5, 0)
        yield from walk(9.61, 0)
        aim(0, 8)
        yield from shot("WaterView", False)
        aim(180, 1)
        yield from shot("Back", False)
        yield from walk(-1.41, 0)
        aim(0)
        yield
        pawn.use_cabin()
        yield from rest(.83)
        check("原路返回后可再次关闭隔离门", abs(gap() - closed) < .1 and pawn.cabin_action() == "开启隔离门")
        yield from walk(-6.8, 0)
        check("值班室后方可登梯", pawn.cabin_action() == "返回悬海城")
        pawn.use_cabin()
    else:
        pawn.toggle_cabin_guide()
    yield from returned(before)


def city_entries():
    yield from walk(20, -9)
    yield from walk(20, -23.94)
    check("悬海城原个人舱可进入", "个人舱" in pawn.deck_name() and pawn.cabin_action() == "更换照片")
    yield from shot("Home")
    yield from walk(20, -9)
    yield from walk(6, -9)
    yield from walk(6, 20)
    aim(90)
    yield
    yield from ride("前往生态区", "战术值班室")
    inspect_kit("生态区")
    yield from ride("返回悬海城", "悬海城")
    check("生态区实体客梯回到广场原梯口", math.dist(point(), [6, 20, 1.62]) < .01)
    yield from walk(6, 18.7)
    yield from walk(30, 18.7)
    yield from walk(30, 14.7)
    aim(90, 5)
    yield from shot("LabStreet")
    yield from walk(30, 20)
    aim(90)
    yield
    yield from shot("LabSign")
    yield from walk(30, 22.1)
    aim(90, 1)
    yield from shot("LabDoor")
    yield from walk(30.7, 23.61)
    aim(110, 4)
    yield from shot("LabAngle")
    aim(90, 0)
    yield
    yield from ride("前往机甲实验室", "机甲实验室")
    check("从实体梯直达检修架", "SM_CR_Rig" in inspect_kit("机甲实验室"))
    yield from shot("LabArrive")
    aim(180)
    yield
    check("实体客梯进场后转身可回城",pawn.cabin_action()=="穿门回城")
    yield from ride("穿门回城", "悬海城")
    check("实验室实体梯原址返回", math.dist(point(), [30, 20, 1.62]) < .01)
    yield from shot("LabReturn")


def visit_vista():
    before=yield from travel(ue.ArkCabinStop.VISTA,"悬海观测室")
    group=inspect_kit("悬海观测室")
    confirm_cycle(group,"观测室初始",1)
    train=group["SM_CR_Tram"]
    at=train.get_world_location().y
    yield from shot("LookoutHUD")
    yield from shot("Lookout",False)
    yield from rest(.62)
    check("观测室悬轨列车在移动",abs(train.get_world_location().y-at)>30)
    if mode!="wide":
        yield from walk(-1.75,-.924)
        yield from push(0,1.55)
        check("观测台无法穿越",.64<point()[0]<.78)
        yield from walk(.3,-.924)
        yield from walk(.3,.838)
        yield from walk(1.74,.838)
        aim(-8,1)
        yield
        check("接近窗边仍操作昼夜",pawn.cabin_action()=="切换星夜")
        yield from shot("NearWindow")
        pawn.use_cabin()
        yield from rest(.78)
        confirm_cycle(group,"观测室入夜途中",None)
        yield from walk(-1.83,.838)
        yield from walk(-2.24,0)
        aim(0,-5.25)
        yield from rest(4.61)
        confirm_cycle(group,"观测室星夜",0)
        yield from shot("LookoutNight")
        yield from shot("LookoutStars",False)
        aim(180)
        yield
        check("观测室入口可以回城",pawn.cabin_action()=="穿门回城")
        pawn.use_cabin()
        yield from returned(before)
        check("观测室切换后广场保持星夜",pawn.cabin_action()=="启动日出")
        yield from shot("CityAfterVista")
        pawn.use_cabin()
        yield from rest(4.65)
        check("回城可恢复日间",pawn.cabin_action()=="切换星夜")
    else:
        pawn.toggle_cabin_guide()
        yield from returned(before)


def interrupt_routes():
    # 在遮罩合上前后各离舰一次，确保没有残留的舞台、菜单、触控或异步回调。
    for stop, delay in [(ue.ArkCabinStop.SUIT, .19), (ue.ArkCabinStop.VISTA,.53), (ue.ArkCabinStop.ANNEX, 1.08)]:
        pawn.toggle_cabin_guide()
        check("启动中途离舰测试", pawn.visit_cabin(stop))
        yield from rest(delay)
        check("换乘中不触发设备或重复选舱", not pawn.cabin_action() and not pawn.visit_cabin(stop))
        controller.toggle_boarding()
        yield from rest(.9)
        check("中途离舰没有残留模型与导航", not pawn.is_aboard() and not collect() and not pawn.cabin_guide_open())
        yield from enter()
    yield from walk(6, -9)
    aim(-42, -12)
    yield
    for i in range(2):
        before = yield from travel(ue.ArkCabinStop.GYM, "健身房")
        if not i:
            pawn.use_cabin()
        check("同一支路快速折返保留暂停状态", pawn.cabin_action() == "启动跑台")
        pawn.toggle_cabin_guide()
        yield from returned(before)
    before = yield from travel(ue.ArkCabinStop.ANNEX, "战术值班室")
    yield from walk(-1.88, 0)
    check("首次到达时隔离门合拢", pawn.cabin_action() == "开启隔离门")
    pawn.use_cabin()
    yield from rest(.88)
    pawn.toggle_cabin_guide()
    yield from returned(before)
    before = yield from travel(ue.ArkCabinStop.GYM, "健身房")
    check("经过其他支路后跑台仍处于暂停", pawn.cabin_action() == "启动跑台")
    pawn.toggle_cabin_guide()
    yield from returned(before)
    before = yield from travel(ue.ArkCabinStop.ANNEX, "战术值班室")
    group = inspect_kit("生态区")
    gap = group["SM_CR_GateR"].get_world_location().y - group["SM_CR_GateL"].get_world_location().y
    yield from walk(-1.9, 0)
    check("重建支路时门扇位置匹配开门状态", gap > 410 and pawn.cabin_action() == "关闭隔离门")
    yield from walk(2, 0)
    check("重建后可直达生态室", "独立生态室" in pawn.deck_name())
    pawn.toggle_cabin_guide()
    yield from returned(before)
    yield from walk(20, -9)
    yield from walk(20, -23.94)
    aim(-82, 11)
    yield
    before = yield from travel(ue.ArkCabinStop.COMMAND, "指挥室")
    aim(180)
    yield
    check("转身可用入口回城", pawn.cabin_action() == "穿门回城")
    pawn.use_cabin()
    yield from returned(before)
    check("从住宅导航也能回到个人舱", "个人舱" in pawn.deck_name() and pawn.cabin_action() == "更换照片")
    controller.toggle_boarding()
    yield from rest(.68)
    check("折返后正常离舰", not pawn.is_aboard() and not collect())


def confirm_cycle(group, name, target):
    chosen = [key for key in ("Shell", "Sea", "Annex", "Water", "Pot", "Rack", "GateL", "Desk", "Rig", "Vista", "Tram", "Bay")
              if "SM_CR_" + key in group]
    values = {}
    for key in chosen:
        material = group["SM_CR_" + key].get_material(0)
        if not isinstance(material, ue.MaterialInstanceDynamic):
            raise RuntimeError("缺少昼夜动态材质 " + key)
        values[key] = round(material.get_scalar_parameter_value("Cycle"), 5)
    result.setdefault("昼夜实参", {})[name] = values
    if "Water" in values:
        check("天窗、侧窗和盆栽一起切换", {"Water", "Sea", "Pot"}.issubset(values))
        check("生态室天窗与侧窗共用材质实例",
              group["SM_CR_Water"].get_material(0) == group["SM_CR_Sea"].get_material(0))
    if target is None:
        valid = all(.01 < val < .99 for val in values.values())
    else:
        valid = all(abs(val - target) < .002 for val in values.values())
    check(name + "舱内昼夜一致", bool(values) and valid and max(values.values()) - min(values.values()) < .001)
    save()


def check_cycle():
    # 先在过渡中换层，再测缓存复用、跨舱和反向切换，最后检查住宅四壁。
    check("广场默认清晨", pawn.cabin_action() == "切换星夜")
    yield from shot("DawnCity", False)
    pawn.use_cabin()
    yield from rest(.33)
    before = yield from travel(ue.ArkCabinStop.SUIT, "机甲实验室")
    group = inspect_kit("机甲实验室")
    confirm_cycle(group, "入夜途中进舱", None)
    yield from rest(4.6)
    confirm_cycle(group, "夜间机甲实验室", 0)
    yield from shot("NightSuit", False)
    pawn.toggle_cabin_guide()
    yield from returned(before)
    check("夜间回城保持星夜", pawn.cabin_action() == "启动日出")
    yield from shot("NightCity", False)
    for code, label in [("Med", "医疗室"), ("Gym", "健身房"), ("Command", "作战指挥室")]:
        before = yield from travel(getattr(ue.ArkCabinStop, code.upper()), label)
        confirm_cycle(inspect_kit(label), "夜间" + label, 0)
        yield from shot("Night" + code, False)
        pawn.toggle_cabin_guide()
        yield from returned(before)
    before = yield from travel(ue.ArkCabinStop.ANNEX, "战术值班室")
    group = inspect_kit("生态区")
    confirm_cycle(group, "夜间值班室与生态室", 0)
    yield from shot("NightWatch", False)
    yield from walk(-3.9, 0)
    aim(0, 4)
    yield from shot("NightGate", False)
    yield from walk(-2., 0)
    aim(0)
    yield
    check("正向提示可以开启隔离门", "开启" in pawn.cabin_tip())
    pawn.use_cabin()
    yield from rest(.95)
    check("开门后不重复提示开门", "已开启" in pawn.cabin_tip())
    yield from walk(0, 0)
    check("门槛上提示保持开启", "保持开启" in pawn.cabin_tip())
    yield from walk(1.45, 0)
    aim(0, 1)
    yield from shot("NightGarden", False)
    check("进入后显示返回值班室方向", "返回值班室" in pawn.cabin_tip())
    yield from walk(-3., 0)
    aim(180)
    yield
    check("返回时显示客梯方向", "返回客梯" in pawn.cabin_tip())
    yield from shot("ToLift")
    yield from walk(-6.8, 0)
    aim(180)
    yield
    check("面向返程梯时显示回城", "前方客梯回悬海城" in pawn.cabin_tip() and pawn.cabin_action() == "返回悬海城")
    yield from shot("AtLift")
    pawn.use_cabin()
    yield from returned(before)
    pawn.use_cabin()
    yield from rest(4.65)
    before = yield from travel(ue.ArkCabinStop.ANNEX, "战术值班室")
    confirm_cycle(inspect_kit("生态区"), "日出复用生态区", 1)
    yield from shot("DayWatchOpen", False)
    pawn.toggle_cabin_guide()
    yield from returned(before)
    before = yield from travel(ue.ArkCabinStop.SUIT, "机甲实验室")
    confirm_cycle(inspect_kit("机甲实验室"), "日出重建机甲实验室", 1)
    pawn.use_cabin()
    yield from rest(.4)
    yield from shot("Paused", False)
    yield from rest(2.1)
    yield from shot("Still", False)
    pawn.toggle_cabin_guide()
    yield from returned(before)
    yield from walk(20, -9)
    yield from walk(20, -23.94)
    check("进入悬海城原个人舱", "个人舱" in pawn.deck_name())
    for angle, tag in [(0, "HomeRight"), (180, "HomeLeft"), (90, "HomeDoor"), (-90, "HomeWall")]:
        aim(angle, -14)
        yield from shot(tag, False)
    controller.toggle_boarding()
    yield from rest(.7)
    check("昼夜与返回提示复查后正常离舰", not pawn.is_aboard() and pawn.can_board())


def run():
    yield from wait(ready, "母港")
    yield from rest(1.55)
    yield from enter()
    if mode == "stand":
        yield from stand_return()
        return
    if mode == "lookout":
        yield from visit_vista()
        yield from city_entries()
        return
    if mode == "cycle":
        yield from check_cycle()
        return
    if mode == "stress":
        yield from interrupt_routes()
        return
    aim(7, 10)
    yield from shot("CityHUD")
    before = record()
    pawn.toggle_cabin_guide()
    yield from shot("Guide")
    yield from push(78, .43)
    check("菜单阻止视角与行走输入", face_same(before) and pawn.cabin_guide_open())
    pawn.toggle_cabin_guide()
    yield
    check("收起导航后仍在悬海城", not pawn.cabin_guide_open() and "悬海城" in pawn.deck_name())
    for args in [
        ("Suit", "机甲实验室", "Halo", "暂停扫描", "恢复扫描", -.868, 1.21),
        ("Med", "医疗室", "Scanner", "暂停扫描", "恢复扫描", -.869, -.49),
        ("Gym", "健身房", "Belt", "暂停跑台", "启动跑台", -1.77, .04),
        ("Command", "作战指挥室", "Globe", "暂停推演", "继续推演", -.86, -.301)
    ]:
        yield from small_room(*args)
    yield from visit_annex()
    yield from visit_vista()
    if mode != "wide":
        yield from city_entries()
    controller.toggle_boarding()
    yield from rest(.7)
    check("正常离舰回母港", not pawn.is_aboard() and pawn.can_board())
    yield from enter()
    check("重新进舰导航默认关闭", not pawn.cabin_guide_open())
    controller.toggle_boarding()
    yield from rest(.4)
    check("再次离舰成功", not pawn.is_aboard())


def tick(_):
    try:
        next(steps)
        return
    except StopIteration:
        result["通过"] = True
    except Exception:
        result["通过"] = False
        result["错误"] = traceback.format_exc()
        ue.log_error("精修走查失败 " + result["错误"])
    save()
    ue.unregister_slate_post_tick_callback(builtins.ark_room_check)
    if world:
        cmd("quit")


def start(sequence):
    global steps
    steps = sequence
    builtins.ark_room_check = ue.register_slate_post_tick_callback(tick)


if __name__ in ("__main__", "<run_path>"):
    start(run())
