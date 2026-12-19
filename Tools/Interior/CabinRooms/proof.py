"""装配独立房间，使用移动前向着色和实际视场，保存首视角、侧看、回程与隔离门机位。"""
import builtins
import os
import json
import traceback
import time
from pathlib import Path
import unreal as ue

dest=Path(os.environ["ARK_REFIT_OUT"])
spec=json.loads((Path(os.environ["ROOM_ART"])/"装配.json").read_text(encoding="utf8"))
record={"通过":False,"画面":{},"网格":{}}
world=pc=pawn=None


def save():
    (dest/"完成.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")


def prepare():
    global world,pc,pawn
    world=ue.find_object(None,"/Game/Voyage/Maps/E04_Mooring.E04_Mooring")
    if world:
        pc=ue.GameplayStatics.get_player_controller(world,0)
        pawn=ue.GameplayStatics.get_player_pawn(world,0)
    return world and pc and pawn


def wait(until,what):
    limit=time.monotonic()+120
    while not until():
        if time.monotonic()>limit:
            raise RuntimeError("等待超时 "+what)
        yield


def settle(n):
    for _ in range(n):
        yield


def cmd(line):
    ue.SystemLibrary.execute_console_command(world,line,pc)


def tagged(tag):
    return ue.GameplayStatics.get_all_actors_with_tag(world,tag)


def place(index,name,door,fov):
    cmd(f"ark.CabinLab {index} {door} {fov}")
    yield from settle(3)
    bodies=tagged("RoomProofStage")
    eyes=tagged("RoomProofEye")
    if len(bodies)!=1 or len(eyes)!=1:
        raise RuntimeError(f"独立装配失败，舞台 {len(bodies)} 个，相机 {len(eyes)} 个")
    if pc.get_view_target()!=eyes[0]:
        raise RuntimeError("测试相机未接管")
    counts={}
    for part in bodies[0].get_components_by_class(ue.StaticMeshComponent):
        mesh=part.get_editor_property("static_mesh")
        n=part.get_instance_count() if isinstance(part,ue.HierarchicalInstancedStaticMeshComponent) else 1
        counts[mesh.get_name()]=counts.get(mesh.get_name(),0)+n
    if sum(counts.values())!=len(spec["舱室"][name])+(180 if name=="Annex" else 0):
        raise RuntimeError("实际零件数与建模清单不符 "+str(counts))
    record["网格"][name]=counts
    return eyes[0]


def capture(eye,tag,x,y,z,yaw,pitch):
    eye.set_actor_location_and_rotation(ue.Vector(x*100,y*100,z*100),ue.Rotator(roll=0,pitch=pitch,yaw=yaw),False,True)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    yield from settle(11)
    file=(dest/(tag+"_.png")).as_posix()
    cmd('Shot filename="'+file+'"')
    yield from wait(lambda:any(f.stat().st_size>200 for f in dest.glob(tag+"_*.png")),"保存 "+tag)
    record["画面"][tag]={"文件":next(dest.glob(tag+"_*.png")).name,"光心米":[x,y,z],"偏航":yaw,"俯仰":pitch}
    save()
    ue.log("独立机位已保存 "+tag)


def run():
    yield from wait(prepare,"母港")
    yield from settle(26)
    for a in ue.GameplayStatics.get_all_actors_of_class(world,ue.Actor):
        if a!=pc and a!=pawn:
            a.set_actor_hidden_in_game(True)
    for i,name in enumerate(["Suit","Med","Gym","Command"]):
        eye=yield from place(i,name,0,88)
        yield from capture(eye,name,-2.24,0,1.62,0,-5.25)
        if i==0:
            yield from capture(eye,"Armor",-.72,-.868,1.42,0,-5)
            yield from capture(eye,"Visor",.995,-.81,1.832,-3,-5)
            yield from capture(eye,"Elbow",.935,-.188,1.46,-30,4)
            yield from capture(eye,"SidePlate",1.27,.295,1.286,-60,-7)
            yield from capture(eye,"Boots",.935,-.727,.536,-9,3)
            yield from capture(eye,"Diagnostics",.394,.813,1.553,60,-3)
            yield from capture(eye,"City",.21,.346,1.61,-89,3)
            yield from capture(eye,"Reverse",1.573,.927,1.618,-164,-3.5)
        if i==3:
            yield from capture(eye,"Chart",-.88,.787,1.62,-43,-9)
    eye=yield from place(4,"Annex",0,92)
    yield from capture(eye,"Watch",-7.28,0,1.62,0,-2.6)
    yield from capture(eye,"Gate",-4.012,0,1.62,0,5)
    yield from capture(eye,"Readers",-5.38,1.62,1.62,34,-15)
    yield from capture(eye,"Lift",-.771,0,1.62,180,-2)
    eye=yield from place(4,"Annex",1,88)
    yield from capture(eye,"Open",-2.89,0,1.62,0,4)
    yield from capture(eye,"Garden",.93,0,1.62,0,1)
    yield from capture(eye,"Tray",1.45,.596,1.61,47,-6)
    yield from capture(eye,"WaterView",9.56,0,1.62,0,8)
    yield from capture(eye,"Back",5.522,0,1.62,180,.75)
    eye=yield from place(5,"Vista",0,88)
    yield from capture(eye,"Vista",-2.24,0,1.62,0,-5.25)
    yield from capture(eye,"Scope",-.25,-1.863,1.64,24,-10)
    yield from capture(eye,"Bench",-.282,.89,1.449,66,-11)
    yield from capture(eye,"Rail",1.874,.254,1.603,-7,-5)
    yield from capture(eye,"FromBay",1.34,.2,1.621,166,-5)


def tick(_):
    try:
        next(steps)
        return
    except StopIteration:
        record["通过"]=True
    except Exception:
        record["错误"]=traceback.format_exc()
        ue.log_error("独立核查失败 "+record["错误"])
    ue.unregister_slate_post_tick_callback(builtins.room_proof)
    save()
    if world:
        cmd("quit")


steps=run()
builtins.room_proof=ue.register_slate_post_tick_callback(tick)
