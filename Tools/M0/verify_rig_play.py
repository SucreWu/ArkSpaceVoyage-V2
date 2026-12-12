"""从游戏组件逐帧取样，复核 M0 活动件的实际 LOD、运动量和完整循环。"""
import builtins
import json
import os
import traceback
from pathlib import Path

import unreal as ue


world = ue.find_object(None, "/Game/Voyage/Maps/M0_RigCheck.M0_RigCheck")
controller = ue.GameplayStatics.get_player_controller(world, 0)
directory = Path(os.environ["ARK_RIG_CHECK_DIR"])
report = directory / "RigCheckPlay.json"
trace = directory / "RigCheckFramesTrace.json"
components = {}
for role in ("RigEngine", "RigDoor"):
    for actor in ue.GameplayStatics.get_all_actors_with_tag(world, role):
        lod, = [int(str(tag)[6:]) for tag in actor.tags if str(tag).startswith("RigLOD")]
        key = f"{role}_LOD{lod}"
        if key in components:
            raise RuntimeError("验收图含重复组件 " + key)
        components[key] = (actor.skeletal_mesh_component, lod)
expected = {f"{role}_LOD{lod}" for role in ("RigEngine","RigDoor") for lod in range(3)}
if set(components) != expected:
    raise RuntimeError(f"验收图的两组六个实例不齐全 {sorted(components)}")
ue.SystemLibrary.execute_console_command(world, "t.MaxFPS 40", controller)
cycles = [[], []]
wrap_times = []
previous_phase = None


def sample(component):
    space = ue.RelativeTransformSpace.RTS_COMPONENT
    petal = component.get_socket_transform("Petal", space)
    piston = component.get_socket_transform("Piston", space)
    door = component.get_socket_transform("RetroDoor", space)
    return [component.get_predicted_lod_level(), component.get_forced_lod(), component.get_position(),
            component.is_playing(), petal.rotation.rotator().yaw, piston.translation.x, door.rotation.rotator().yaw]


def cycle_result(rows, key, lod):
    samples = [row["components"][key] for row in rows]
    current, forced, phase, playing, petal, piston, door = zip(*samples)
    def span(values):
        return round(max(values) - min(values), 4)
    passed = (len(rows) >= 15 and span(phase) > 1.75 and set(current) == {lod} and set(forced) == {lod + 1}
              and all(playing) and 18 < span(petal) < 21 and 215 < span(piston) < 235 and 102 < span(door) < 112)
    return {"samples": len(rows), "phase_seconds": [round(min(phase), 4), round(max(phase), 4)],
            "predicted_lod": sorted(set(current)), "forced_lod": sorted(set(forced)),
            "always_playing": all(playing), "petal_sweep_deg": span(petal), "piston_stroke_cm": span(piston),
            "door_sweep_deg": span(door), "passed": passed}


def write_result():
    results = [{key: cycle_result(cycle, key, lod) for key, (_, lod) in components.items()} for cycle in cycles]
    camera = list(map(str, controller.get_view_target().tags))
    passed = "RigCheckCamera" in camera and all(r["passed"] for cycle in results for r in cycle.values())
    output = {"cycles": results, "active_camera_tags": camera, "time_at_wrap_game_s": wrap_times, "passed": passed}
    report.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    trace.write_text(json.dumps(cycles, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def finish():
    ue.unregister_slate_post_tick_callback(builtins.m0_rig_callback)
    ue.SystemLibrary.execute_console_command(world, "quit", controller)


def tick(_):
    global previous_phase
    try:
        phase = next(iter(components.values()))[0].get_position()
        game_time = ue.GameplayStatics.get_time_seconds(world)
        if previous_phase is not None and phase < previous_phase - 0.5:
            wrap_times.append(round(game_time, 4))
        previous_phase = phase
        if len(wrap_times) == 3:
            write_result()
            finish()
        elif wrap_times:
            cycles[len(wrap_times)-1].append({"game_s": round(game_time, 6),
                "components": {key: sample(component) for key, (component, _) in components.items()}})
    except Exception:
        report.write_text(json.dumps({"passed": False, "error": traceback.format_exc()}, ensure_ascii=False),
                          encoding="utf-8")
        finish()


builtins.m0_rig_callback = ue.register_slate_post_tick_callback(tick)
