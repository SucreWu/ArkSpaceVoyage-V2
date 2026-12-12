"""以 20 帧固定步长复验仙女座全景、穿越、接管、切站和暂停恢复。"""
import builtins
import json
import os
import traceback
from pathlib import Path

import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
out = (PROJECT / os.environ["ARK_VIS_DIR"]).resolve()
world = ue.find_object(None,"/Game/Voyage/Maps/Extragalactic_Cruise.Extragalactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world,0)
log = {"检查":[],"画面":{}}
movie = os.environ.get("ARK_VIS_PASS") == "Film"


def check(msg,ok):
    if not ok:
        raise RuntimeError(msg)
    log["检查"].append(msg)


def pause(count):
    for _ in range(count):
        yield


def shot(label,hud=False):
    pawn = pc.get_controlled_pawn()
    path = out/(label+"_.png")
    pos = pawn.get_tour_ship_location()
    log["画面"][label]=[pawn.get_tour_progress(),[pos.x,pos.y,pos.z],pc.get_voyage_action_label()]
    option = "ShowUI " if hud else ""
    ue.SystemLibrary.execute_console_command(world,f'Shot {option}filename="{path.as_posix()}"',pc)
    yield


def run():
    yield from pause(100)
    pawn = pc.get_controlled_pawn()
    targets = list(ue.ArkExtragalacticBody)
    pc.warp_to_extragalactic_body(targets[0])
    yield from pause(30)
    check("全景提供旋臂入口",pc.get_voyage_action_label()=="穿越旋臂")
    yield from shot("overview")
    yield from shot("entry",True)
    pc.activate_voyage_action()
    check("起航后有暂停入口",pawn.is_local_tour_cruising() and pc.get_voyage_action_label()=="暂停航行")
    start = pawn.get_tour_ship_location()
    for i in range(500):
        if movie or i%30==0:
            yield from shot(f"p{i:04d}")
        else:
            yield
    check("月舰沿旋臂移动超过四十公里",(start-pawn.get_tour_ship_location()).length()>4000000)
    check("终点可返回星系全景",pc.get_voyage_action_label()=="返回星系全景")
    yield from shot("end",True)
    pc.activate_voyage_action()
    yield from pause(6)
    check("返回后航线已释放",not pawn.has_local_tour() and pc.get_voyage_action_label()=="穿越旋臂")
    yield from shot("return")
    pc.activate_voyage_action()
    yield from pause(110)
    pc.activate_voyage_action()
    p0 = pawn.get_tour_progress()
    a = pawn.get_tour_ship_location()
    yield from pause(20)
    check("点暂停后舰位与进度维持不变",p0==pawn.get_tour_progress() and (a-pawn.get_tour_ship_location()).length()<1)
    pc.activate_voyage_action()
    yield from pause(35)
    check("恢复后进度继续",pawn.get_tour_progress()>p0)
    pawn.set_move_stick_input(ue.Vector2D(1,0))
    yield from pause(18)
    pawn.set_move_stick_input(ue.Vector2D(0,0))
    yield from pause(22)
    check("摇杆接管后松手悬停",pc.get_voyage_action_label()=="续飞")
    yield from shot("manual",True)
    pc.activate_voyage_action()
    yield from pause(50)
    check("接管后能重新进入航线",pawn.is_local_tour_cruising())
    pawn.reset_active_view_to_initial()
    yield from pause(8)
    check("还原跟舰视角不会退回全景",(pawn.get_actor_location()-pawn.get_tour_ship_location()).length()<250000)
    pc.warp_to_extragalactic_body(targets[2])
    yield from pause(20)
    check("途中切站不会沿用旧航线",not pawn.has_local_tour() and pc.get_voyage_action_label()=="掠过尘带")
    yield from shot("switch")
    pc.set_star_map_open(True)
    yield from pause(10)
    yield from shot("menu",True)
    yield from pause(10)
    check("采集帧完整",all((out/(k+"_00000.png")).exists() for k in log["画面"]))


def tick(_):
    try:
        next(runner)
        return
    except StopIteration:
        log["通过"]=True
    except Exception:
        log["错误"]=traceback.format_exc()
        ue.log_error(log["错误"])
    (out/"result.json").write_text(json.dumps(log,ensure_ascii=False,indent=2),"utf-8")
    ue.unregister_slate_post_tick_callback(builtins.spiral_test)
    ue.SystemLibrary.execute_console_command(world,"quit",pc)


runner = run()
builtins.spiral_test = ue.register_slate_post_tick_callback(tick)
