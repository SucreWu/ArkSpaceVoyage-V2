"""在独立用户目录复查悬海城两处客梯、门槛和跨舱操作，只使用游戏移动与交互接口。"""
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
mode = os.getenv("ARK_REFIT_MODE", "ports")
result = {"检查": [], "机位": {}, "换乘": [], "模式": mode, "步长": fps}
world = controller = pawn = None


def save():
    (dest / "取证.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def ready():
    global world, controller, pawn
    world = ue.find_object(None, "/Game/Voyage/Maps/E04_Mooring.E04_Mooring")
    if world:
        controller = ue.GameplayStatics.get_player_controller(world, 0)
        pawn = ue.GameplayStatics.get_player_pawn(world, 0)
    return pawn is not None and controller is not None


def check(label, passed):
    if not passed:
        raise RuntimeError(label)
    result["检查"].append(label)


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
    if mode == "stress":
        return
    ue.AutomationLibrary.finish_loading_before_screenshot()
    yield from rest(.35)
    file = (dest / (tag + "_.png")).as_posix()
    cmd(f'Shot {"ShowUI " if ui else ""}filename="{file}"')
    yield from wait(lambda: any(f.stat().st_size > 200 for f in dest.glob(tag + "_*.png")), "保存原图 " + tag)
    result["机位"][tag] = dict(record(), 文件=next(dest.glob(tag + "_*.png")).name)
    save()


def walk(x, y):
    for _ in range(900):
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
        actions = ("暂停扫描", "恢复扫描") if target == "机甲实验室" else ("返回悬海城",)
        yield from wait(lambda: pawn.cabin_action() in actions, "客梯交还控制")
    result["换乘"].append({"起点": before, "终点": record(), "墙钟秒": round(time.perf_counter() - start, 4),
                         "固定步长秒": round(clock() - at, 4)})
    yield from rest(.42)


def directions():
    labels = [part for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
              for part in actor.get_components_by_class(ue.ProceduralMeshComponent)
              if part.component_has_tag("CityDirections")]
    check("全城门牌共用一个网格节", len(labels) == 1 and labels[0].get_num_sections() == 1)
    part = labels[0]
    sheet = part.get_material(0).get_texture_parameter_value("Image")
    check("门牌使用一张独立 1K 图集", sheet is not None and sheet.get_name() == "T_CityWayfinding"
          and (sheet.blueprint_get_size_x(), sheet.blueprint_get_size_y()) == (1024, 1024))
    check("指路牌没有新增碰撞", part.get_collision_enabled() == ue.CollisionEnabled.NO_COLLISION)


def ports():
    yield from enter()
    aim(7, 10)
    yield from shot("B", False)
    directions()
    yield from walk(20, -9)
    aim(-90, 6)
    yield from shot("HomeSign")
    pawn.use_cabin()
    yield from rest(4.9)
    yield from shot("HomeNight")
    pawn.use_cabin()
    yield from walk(6, -9)
    aim(90, 1)
    yield from shot("Plaza")
    yield from walk(6, 10.5)
    aim(90, 5)
    yield from shot("Sign08")
    yield from walk(6, 18.80)
    aim(90)
    yield from shot("Before08")
    check("门区外无误触", "生态" not in pawn.cabin_action())
    yield from walk(6, 20)
    for name, yaw in [("Front", 90), ("Back", -90), ("Side", 0)]:
        aim(yaw)
        yield from shot(name)
        check("D08 正面可进，侧面与背面不误触 " + name, pawn.cabin_action() == ("前往生态区" if yaw == 90 else ""))
    yield from walk(6, 23.5)
    yield from walk(7.08, 23.5)
    aim(0)
    yield from shot("Wall")
    check("顶住侧墙不显示进梯按钮", not pawn.cabin_action())
    pawn.use_cabin()
    yield from rest(1.8)
    check("贴墙尝试操作仍在悬海城", "悬海城" in pawn.deck_name())
    start = point()
    pawn.set_move_stick_input(ue.Vector2D(0, 1))
    yield from rest(.5)
    pawn.set_move_stick_input(ue.Vector2D(0, 0))
    yield
    check("贴墙前推不会越过侧面行走边界", start[0] <= point()[0] <= 7.121)
    yield from shot("WallPush")
    yield from walk(6, 23.5)
    aim(90)
    yield from shot("FaceAgain")
    yield from ride("前往生态区", "战术值班室")
    yield from shot("Watch")
    check("普通入口保留六个台架和一百八十株水培苗", hydro_complete())
    yield from walk(-2, 0)
    check("隔离门可操作", "开启" in pawn.cabin_action())
    pawn.use_cabin()
    yield from rest(.95)
    yield from walk(0, 0)
    pawn.use_cabin()
    yield from rest(.9)
    check("停在门槛上无法主动关门", not pawn.cabin_action())
    yield from walk(1.98, 0)
    aim(0)
    yield from shot("Garden")
    yield from shot("GardenClean", False)
    for name, x, y, yaw, pitch in [("Cell", 2.5, .81, 90, -9), ("SideRack", 4.65, .95, 144, -6),
                                    ("Bottom", 3.2, .56, 112, -34), ("Top", 2.1, .65, 71, 23),
                                    ("Window", 10.5, 0, 0, 0), ("Reverse", 9.7, 0, 180, 0)]:
        yield from walk(x, y)
        aim(yaw, pitch)
        yield from shot(name, False)
    yield from walk(-6.8, 0)
    yield from ride("返回悬海城", "悬海城")
    check("从生态区返回原梯落点", math.dist(point(), [6, 20, 1.62]) < .01)
    pawn.use_cabin()
    yield from rest(1.9)
    check("回到广场后误点不会原路换乘", "悬海城" in pawn.deck_name())
    yield from shot("Return08")
    yield from walk(6, 18.7)
    yield from walk(30, 18.7)
    yield from walk(30, 10.5)
    aim(90, 5)
    yield from shot("SignLab")
    yield from walk(30, 20)
    aim(0)
    yield
    check("侧看实验室 不误触", not pawn.cabin_action())
    aim(90)
    yield from shot("DoorLab")
    yield from ride("前往机甲实验室", "机甲实验室")
    yield from shot("Lab")
    aim(180)
    yield
    yield from ride("穿门回城", "悬海城")
    check("从机甲实验室返回原梯落点", math.dist(point(), [30, 20, 1.62]) < .01)
    yield from shot("ReturnLab")
    controller.toggle_boarding()
    yield from rest(.4)
    check("正常离舰", not pawn.is_aboard())


def mixed():
    # 先在两个支路换乘中途离舱，再交替换乘和折返。退出不得把旧进度或残留的按键带入广场。
    yield from enter()
    for along, action, delay in ((6, "前往生态区", .19), (30, "前往机甲实验室", 1.02)):
        yield from walk(along, -9)
        yield from walk(along, 20)
        aim(90)
        yield
        check("换乘前正对 " + action, pawn.cabin_action() == action)
        pawn.use_cabin()
        yield from rest(delay)
        check("换乘中屏蔽重复操作 " + action, not pawn.cabin_action())
        controller.toggle_boarding()
        yield from rest(.8)
        check("中途离舰恢复母港 " + action, not pawn.is_aboard() and pawn.can_board())
        yield from enter()
        directions()
    yield from walk(6, -9)
    yield from walk(6, 18)
    previous = 6
    for turn, along in enumerate((6, 6, 30, 30, 6, 30, 6), 1):
        title = "第" + str(turn) + "次换乘 "
        if along != previous:
            yield from walk(along, 18)
        previous = along
        yield from walk(along, 20)
        aim(90)
        yield
        if along == 6:
            yield from ride("前往生态区", "战术值班室")
            check(title+"水培实例数稳定", hydro_complete())
            yield from walk(-2, 0)
            if turn == 1:
                check("首次到达时隔离门关闭", pawn.cabin_action()=="开启隔离门")
                pawn.use_cabin()
                yield from rest(1.)
            check(title+"隔离门保持开启", pawn.cabin_action() == "关闭隔离门")
            yield from walk(2, 0)
            check(title+"可通过隔离门", "生态室" in pawn.deck_name())
            yield from walk(-6.8, 0)
        else:
            yield from ride("前往机甲实验室", "机甲实验室")
            check(title+"远端水培组件已释放", not plant_count())
            if turn == 3:
                check("首次到达时可暂停扫描", pawn.cabin_action() == "暂停扫描")
                pawn.use_cabin()
                yield
            check(title+"检修台恢复上次暂停状态", pawn.cabin_action() == "恢复扫描")
            aim(180)
            yield
        yield from ride("返回悬海城" if along == 6 else "穿门回城", "悬海城")
        check(title+"返回原门口", math.dist(point(), [along,20,1.62])<.02)
        directions()
        yield from walk(along, 18)
    controller.toggle_boarding()
    yield from rest(.8)
    yield from enter()
    directions()
    controller.toggle_boarding()
    yield from rest(.4)
    check("连续换乘后正常离舰", not pawn.is_aboard())


def hydro_complete():
    # 当前整舱三种生长期各占六十杯。架体与苗分别使用独立的层级实例组件。
    crops = {row["模型"]: row["实例"] for row in plant_count()}
    racks = []
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
        for part in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            mesh = part.get_editor_property("static_mesh")
            if mesh and mesh.get_name() == "SM_CR_Rack":
                racks.append(part.get_instance_count())
    return crops == {"SM_Hydro" + name: 60 for name in ("Leaf", "Sprout", "Heart")} and racks == [6]


def plant_count():
    rows=[]
    for actor in ue.GameplayStatics.get_all_actors_of_class(world,ue.Actor):
        for part in actor.get_components_by_class(ue.StaticMeshComponent):
            asset=part.get_editor_property("static_mesh")
            if not asset or not asset.get_name().startswith("SM_Hydro"):
                continue
            inst=isinstance(part,ue.HierarchicalInstancedStaticMeshComponent)
            rows.append({"模型":asset.get_name(),"类型":part.get_class().get_name(),
                         "原点厘米":list(part.get_world_location().to_tuple()),
                         "材质":part.get_material(0).get_name(),"实例":part.get_instance_count() if inst else 0})
    return rows


def dwell(tag):
    yield from rest(.58)
    ue.log("水培读数开始 "+tag)
    yield from rest(2.12)
    ue.log("水培读数结束 "+tag)


def view_cell(tag,x,y,yaw,pitch,camera=True):
    yield from walk(x,y)
    aim(yaw,pitch)
    if camera:
        yield from dwell(tag)
    yield from shot(tag,False)


def approach_cell(active):
    prefix="New" if active else "Base"
    cmd("ark.Interior.HydroPilot "+str(int(active)))
    yield
    check("样板开关已设置 "+prefix,ue.SystemLibrary.get_console_variable_int_value("ark.Interior.HydroPilot")==int(active))
    yield from enter()
    yield from walk(6,-9)
    yield from walk(6,20)
    aim(90)
    yield from ride("前往生态区","战术值班室")
    comps=plant_count()
    result.setdefault("装配",{})[prefix]=comps
    save()
    if active:
        check("一槽三组且只替换一格",len(comps)==4 and sorted(e["实例"] for e in comps)==[0,2,3,4])
        check("四组共用同一个材质实例",len(set(e["材质"] for e in comps))==1)
        check("网格统一定位到第一架中层",all(math.dist(e["原点厘米"],[250,238,140])<.01 for e in comps))
    else:
        check("关闭样板即保留原程序化舱段",not comps)
    yield from walk(-2,0)
    pawn.use_cabin()
    yield from rest(.96)
    yield from walk(0,0)
    check("隔离门门槛处保持开启",not pawn.cabin_action())
    yield from walk(1.98,0)
    aim(0)
    return prefix


def visit(active):
    # 试玩也走登舰、客梯和开门操作。到达后停止全部引导，交还原有控制器。
    prefix=yield from approach_cell(active)
    yield from walk(1.23,.04)
    aim(58,-6)
    yield from rest(.35)
    result["移交"]=record()
    check("桌面试玩到达首架", "独立生态室" in pawn.deck_name() and math.dist(point(),[1.23,.04,1.62])<.03)
    check("视角正对单格",abs(result["移交"]["偏航度"]-58)<.25 and abs(result["移交"]["俯仰度"]+6)<.25)
    if mode=="visitCheck":
        yield from shot(prefix+"Desk",True)
        yield from walk(2.5,.72)
        aim(90,-9)
        yield from shot(prefix+"Step",True)
        yield from walk(1.8,0)
        yield from walk(-6.8,0)
        yield from ride("返回悬海城","悬海城")
        controller.toggle_boarding()
        yield from rest(.4)
        check("试玩后可沿原路返回母港",not pawn.is_aboard())


def garden(active):
    prefix=yield from approach_cell(active)
    yield from shot(prefix+"Entrance",True)
    for args in [("Garden",1.98,0,0,0),("Rack",1.23,.04,58,-6),("Cell",2.5,.81,90,-9),
                 ("Heart",2.66,1.29,99,2),("Lamp",2.12,1.02,70,21),("Side",4.65,.95,144,-6),
                 ("Feed",4.32,1.22,125,-11),("Pump",4.38,1.18,123,-46),("Empty",2.32,.89,83,-16),
                 ("Outlet",.63,1.19,59,-10),("ReturnPump",.63,1.56,54,-54),
                 ("Sill",1.11,.07,4,-2)]:
        yield from view_cell(prefix+args[0],*args[1:])
    if active:
        cmd("ShowFlag.Bloom 0")
        yield from view_cell(prefix+"NoBloom",2.5,.81,90,-9,False)
        cmd("ShowFlag.Bloom 1")
        yield from walk(2.5,1.38)
        aim(90)
        pawn.set_move_stick_input(ue.Vector2D(0,1))
        yield from rest(.41)
        pawn.set_move_stick_input(ue.Vector2D(0,0))
        yield
        check("架前不可穿杯，净带仍为原宽度",1.28 < point()[1]<1.571)
        yield from walk(.655,.94)
    yield from walk(.655,3.65)
    yield from view_cell(prefix+"Rear",2.5,4.132,-90,-7)
    yield from walk(.655,4.132)
    yield from walk(.655,0)
    for args in [("Walk",5.27,0,0,0),("Approach",8.14,0,0,0),("Window",10.50,0,0,0),
                 ("Left",10.50,-.86,0,0),("Right",10.50,.86,0,0),("Vent",11.27,.75,16,-41),
                 ("Widest",11.47,0,0,-7),("Reverse",9.70,0,180,0)]:
        yield from view_cell(prefix+args[0],*args[1:])
    check("回看可见已开启的生态区与原隔离门", "生态" in pawn.deck_name() and not pawn.cabin_action())
    yield from view_cell(prefix+"Far",10.55,-.17,163,-3)
    # 连续平移和原路折返。一路都沿现有可走区域，不挪动物理限制。
    yield from walk(.64,.79)
    for axis in (1,-1):
        aim(90,0)
        pawn.set_move_stick_input(ue.Vector2D(-axis*.37,0))
        yield from rest(2.77)
        pawn.set_move_stick_input(ue.Vector2D(0,0))
        yield
        check("横移不越界 "+str(axis),.14<point()[0]<4.9 and .68<point()[1]<.9)
    yield from walk(1.6,0)
    check("生态侧关闭门可用","关闭" in pawn.cabin_action())
    pawn.use_cabin()
    yield from rest(.85)
    aim(180)
    yield from shot(prefix+"Closed",True)
    pawn.use_cabin()
    yield from rest(.95)
    yield from walk(-6.8,0)
    yield from ride("返回悬海城","悬海城")
    check("返回原 D08 客梯",math.dist(point(),[6,20,1.62])<.01)
    aim(90)
    yield
    yield from ride("前往生态区","战术值班室")
    check("复用时组件不增殖",len(plant_count())==len(comps))
    yield from ride("返回悬海城","悬海城")
    controller.toggle_boarding()
    yield from rest(.62)
    check("离舰完成 "+prefix,not pawn.is_aboard())


def capture_move(tag,seconds,x,y,yaw,pitch):
    # 固定步长逐帧推摇杆和视线，镜头位置始终由游戏碰撞解算。前 20% 与后 20% 匀变速。
    start=record()
    sx,sy,_=start["光心米"]
    frames=round(seconds*fps)
    track=result["帧"]
    offset=len(track)
    s=start["偏航度"]
    bend=math.remainder(yaw-s,360)
    count=0
    for i in range(frames):
        t=(i+1)/frames
        k=t*t/.32 if t<.2 else 1-(1-t)**2/.32 if t>.8 else (t-.1)/.8
        a=start["俯仰度"]+(pitch-start["俯仰度"])*k
        h=s+bend*k
        aim(h,a)
        u=math.cos(math.radians(h))
        v=math.sin(math.radians(h))
        px,py,_=point()
        dx,dy=sx+(x-sx)*k-px,sy+(y-sy)*k-py
        mag=math.hypot(dx,dy)*fps/3.65
        if mag>1.03:
            count+=1
        f=fps/3.65*min(1,1/max(.0001,mag))
        pawn.set_move_stick_input(ue.Vector2D((dy*u-dx*v)*f,(dx*u+dy*v)*f))
        n=len(track)
        path=dest/f'v{n:05d}_.png'
        cmd(f'Shot filename="{path.as_posix()}"')
        yield
        actual=pawn.get_actor_rotation()
        track.append([n,*point()[:2],round(actual.yaw,3),round(actual.pitch,3)])
    pawn.set_move_stick_input(ue.Vector2D(0,0))
    result["片段"].append({"名称":tag,"开始帧":offset,"帧数":frames,"限速帧":count,"终点":record()})
    check("走到指定位置 "+tag,math.dist([x,y],point()[:2])<.028)
    save()


def film(active):
    cmd("ark.Interior.HydroPilot "+str(int(active)))
    yield
    yield from enter()
    yield from walk(6,-9)
    yield from walk(6,20)
    aim(90)
    yield from ride("前往生态区","战术值班室")
    check("录制前组件核对",len(plant_count())==(4 if active else 0))
    yield from walk(-1.82,0)
    pawn.use_cabin()
    yield from rest(1.12)
    yield from walk(.81,0)
    aim(0,0)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    yield from rest(1.35)
    result.update({"帧":[],"片段":[],"样板":active})
    moves=[
        ("门内望向星窗",.85,.81,0,0,0),
        ("转向首架",1.94,1.24,.04,58,-6),
        ("看清全格",.62,1.24,.04,58,-6),
        ("走近叶缘",2.38,2.64,1.269,99,1.5),
        ("贴近成熟株",.60,2.64,1.269,99,1.5),
        ("沿架走向供水",2.57,4.32,1.22,125,-13),
        ("向下看导流",1.04,4.31,1.20,126,-28),
        ("退回正面",1.83,2.50,.81,90,-9),
        ("横移至回流盒",2.55,.67,1.15,59,-12),
        ("转回主通道",1.8,1.98,0,0,0),
        ("沿中线走近舷窗",4.42,10.50,0,0,0),
        ("偏左观察",1.15,10.50,-.86,0,0),
        ("横移看视差",2.08,10.50,.86,0,0),
        ("查看回风缝",1.27,11.23,.79,15,-38),
        ("抬起视线",1.52,10.45,.49,2,-2),
        ("回看隔离门",3.4,10.67,0,180,0),
        ("沿原路折返",3.95,1.68,0,180,0),
        ("门槛保持开启",1.33,-1.71,0,180,0)]
    for params in moves:
        yield from capture_move(*params)
    yield from rest(.7)
    check("逐帧输出完整",len(list(dest.glob("v*_*.png")))==len(result["帧"]))
    yield from walk(-6.8,0)
    yield from ride("返回悬海城","悬海城")
    controller.toggle_boarding()
    yield from rest(.4)
    check("录制后正常离舰",not pawn.is_aboard())


def run():
    yield from wait(ready, "母港就绪")
    yield from rest(1.55)
    if mode in ("visit","visitCheck"):
        yield from visit(os.getenv('ARK_REFIT_CELL')=='1')
    elif mode == "mixed":
        yield from mixed()
    elif mode=='motion':
        yield from film(os.getenv('ARK_REFIT_CELL')=='1')
    elif mode=='garden':
        # 固定机位必须同时记录原景和样板。WithCell 仅决定连续取帧的版本。
        yield from garden(False)
        yield from garden(True)
    else:
        yield from ports()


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
    ue.unregister_slate_post_tick_callback(builtins.ark_refit_handle)
    if mode=="visit":
        if pawn:
            pawn.set_move_stick_input(ue.Vector2D(0,0))
        ue.log("已交还游戏控制，可自由漫游" if result["通过"] else "引导已停止，可自行进入 D08")
    elif world:
        cmd("quit")


steps = run()
builtins.ark_refit_handle = ue.register_slate_post_tick_callback(tick)
