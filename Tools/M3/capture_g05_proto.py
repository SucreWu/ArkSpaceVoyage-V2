"""Capture G05 Crab Nebula M1 3D Volumetric Raymarching prototype in UE 5.8 ES31 (front + 65deg orbit + zoomed inside)."""
import builtins
import time
from pathlib import Path
import unreal as ue

SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = SAVED / "M0Checks/Vol3D_Proto"
OUT_DIR.mkdir(parents=True, exist_ok=True)

world = ue.find_object(None, "/Game/Voyage/Maps/Galactic_Cruise.Galactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"t0": time.monotonic(), "stage": 0, "stage_t": 0.0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_g05_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def tick(_):
    now = time.monotonic()
    elapsed = now - state["t0"]
    if elapsed < 3.0:
        return
    pawn = pc.get_controlled_pawn()
    if not pawn:
        return

    if state["stage"] == 0:
        ue.SystemLibrary.execute_console_command(world, "stat fps", pc)
        pawn.warp_to_galactic_body(list(ue.ArkGalacticBody)[4])  # G05_CrabM1
        state["stage"] = 1
        state["stage_t"] = now
        return

    dt = now - state["stage_t"]
    if state["stage"] == 1:
        # Wait 10s on first shot so any async shader compilation finishes 100%
        if dt > 10.0:
            p = OUT_DIR / "G05_Vol3D_Front.png"
            ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{p.as_posix()}"', pc)
            ue.log(f"[VOL3D_PROTO] Shot {p}")
            state["stage"] = 2
            state["stage_t"] = now
    elif state["stage"] == 2:
        if dt > 0.8:
            # Side 65-degree 3D orbit view (radius 26 km -> dist ~82 km)
            pawn.set_inspect_distance_instant(8200000.0, -25.0, -18.0)
            state["stage"] = 3
            state["stage_t"] = now
    elif state["stage"] == 3:
        if dt > 1.2:
            p = OUT_DIR / "G05_Vol3D_Side65.png"
            ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{p.as_posix()}"', pc)
            ue.log(f"[VOL3D_PROTO] Shot {p}")
            # Zoom RIGHT INSIDE the Crab Nebula (radius is 30.5 km -> camera at 12 km = deep inside!)
            pawn.set_inspect_distance_instant(1400000.0, -90.0, -4.0)
            state["stage"] = 4
            state["stage_t"] = now
    elif state["stage"] == 4:
        if dt > 1.2:
            p = OUT_DIR / "G05_Vol3D_Inside.png"
            ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{p.as_posix()}"', pc)
            ue.log(f"[VOL3D_PROTO] Shot {p}")
            state["stage"] = 5
            state["stage_t"] = now
    elif state["stage"] == 5:
        if dt > 0.6:
            finish()


builtins.ark_g05_cb = ue.register_slate_post_tick_callback(tick)
