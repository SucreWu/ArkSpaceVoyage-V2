"""在独立的 UE 游戏目录验证两处局部观测，按同一输入序列采集连续帧与复拍结果。"""
import builtins
import json
import math
import os
from pathlib import Path
import traceback
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
OUT = (PROJECT / os.environ["ARK_VIS_DIR"]).resolve()
ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve()
world = ue.find_object(None, "/Game/Voyage/Maps/Extragalactic_Cruise.Extragalactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
pawn = pc.get_controlled_pawn()
LOG = {"检查": [], "画面": {}}
movie = os.getenv("ARK_REGION_MOVIE") == "1"


def check(label, ok):
    if not ok:
        raise RuntimeError(label)
    LOG["检查"].append(label)


def pause(ticks):
    for _ in range(ticks):
        yield


def shot(label, hud=False):
    p = OUT / (label+"_.png")
    x = pawn.get_actor_location()
    a = pawn.get_actor_rotation()
    LOG["画面"][label] = [[x.x,x.y,x.z], a.pitch, a.yaw, pc.get_voyage_action_label()]
    flag = "ShowUI " if hud else ""
    ue.SystemLibrary.execute_console_command(world, f'Shot {flag}filename="{p.as_posix()}"', pc)
    yield


def run():
    check("独立试拍目录",OUT in ROOT.parents and not (ROOT/"StarStele/Archive.json").exists())
    bodies = list(ue.ArkExtragalacticBody)
    yield from pause(90)
    for idx,code,label in ((4,"X05","查看蜘蛛星云"),(5,"X06","查看双核")):
        pc.warp_to_extragalactic_body(bodies[idx])
        yield from pause(72)
        start=pawn.get_actor_location()
        check(code+" 广域控件",pc.get_voyage_action_label()==label)
        yield from shot(code+"_a")
        yield from shot(code+"_entry", True)
        for frame in range(210):
            if frame==15:
                pc.activate_voyage_action()
            if frame==55:
                check(code+" 单击进入近景", pc.get_voyage_action_label()=="返回星系全景")
                check(code+" 镜头靠近局部区域", (pawn.get_actor_location()-start).length()>2000000)
            if 43<=frame<145:
                # 平缓转到接近侧面再返回正面，在视频中检查两种角度的光量变化。
                step=2.0*math.pi/102
                phase=(frame-43)*step
                delta=0.5*(math.cos(phase)-math.cos(phase+step))
                pawn.add_orbit_or_look_input(72.0*delta, -14.0*delta)
            if frame==155:
                pc.activate_voyage_action()
            if movie or frame in (19,22,25,32,55,79,103,140,154,160,165,200):
                yield from shot(f"{code}_p{frame:03d}")
            else:
                yield
        check(code+" 拉远复位",pc.get_voyage_action_label()==label and (pawn.get_actor_location()-start).length()<2000)
        pawn.set_move_stick_input(ue.Vector2D(0,1))
        yield from pause(94)
        pawn.set_move_stick_input(ue.Vector2D(0,0))
        yield from pause(36)
        check(code+" 持续前推进入局部",pc.get_voyage_action_label()=="返回星系全景")
        yield from shot(code+"_stop")
        yield from shot(code+"_hud",True)
        pos = pawn.get_actor_location()
        for name,yaw in (("back",180.0), ("edge",-90.0)):
            pawn.add_orbit_or_look_input(yaw,0.0)
            yield from pause(30)
            yield from shot(code+"_"+name)
        pawn.add_orbit_or_look_input(-14.0,-17.0)
        yield from pause(30)
        yield from shot(code+"_side")
        check(code+" 近景可以环绕",(pos-pawn.get_actor_location()).length()>1000000)
        old=pawn.get_actor_location()
        pawn.capture_shutter_photo()
        yield from pause(50)
        pc.warp_to_extragalactic_body(bodies[2])
        yield from pause(20)
        check(code+" 切站清除近景",not pawn.has_local_tour() and pc.get_voyage_action_label()=="掠过尘带")
        pc.replay_archive_photo(0)
        yield from pause(45)
        yield from shot(code+"_replay")
        check(code+" 相册还原近景方向和位置", pc.get_voyage_action_label()=="返回星系全景"
              and (pawn.get_actor_location()-old).length()<80)
        pawn.reset_active_view_to_initial()
        yield from pause(20)
        check(code+" 一键还原广域",pc.get_voyage_action_label()==label)
    yield from pause(30)
    check("所有截图写入完成",all((OUT/(k+"_00000.png")).exists() for k in LOG["画面"]))


def tick(_):
    try:
        next(it)
        return
    except StopIteration:
        LOG["通过"]=True
    except Exception:
        LOG["错误"]=traceback.format_exc()
        ue.log_error(LOG["错误"])
    (OUT/"result.json").write_text(json.dumps(LOG,ensure_ascii=False,indent=2),"utf-8")
    ue.unregister_slate_post_tick_callback(builtins.region_test)
    ue.SystemLibrary.execute_console_command(world,"quit",pc)


it=run()
builtins.region_test=ue.register_slate_post_tick_callback(tick)
