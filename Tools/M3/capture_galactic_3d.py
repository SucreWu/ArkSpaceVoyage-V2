"""Capture ES31 2160x1080 renders for all True-3D Milky Way wonders (including upgraded 3D G04/G05/G06/G08/G09/G10 + G12)."""
import builtins
import os
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = PROJECT / (os.getenv("ARK_FEAST_DIR") or SAVED / "M0Checks/FeastVerify")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    (3, "15_G04_OrionM42_3D"),
    (4, "16_G05_CrabM1_3D"),
    (5, "17_G06_RingM57_3D"),
    (7, "18_G08_Pillars_3D"),
    (8, "19_G09_Horsehead_3D"),
    (9, "20_G10_Homunculus_3D"),
    (11, "21_G12_SgrA_3D"),
]

world = ue.find_object(None, "/Game/Voyage/Maps/Galactic_Cruise.Galactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_gal_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def tick(_):
    state["frame"] += 1
    if state["frame"] < 260:
        return
    pawn = pc.get_controlled_pawn()
    if not pawn:
        return
    if state["idx"] == -1:
        state["idx"] = 0
        state["step"] = 0
        pawn.warp_to_galactic_body(list(ue.ArkGalacticBody)[SHOTS[0][0]])
        return
    state["step"] += 1
    _, name = SHOTS[state["idx"]]
    if state["step"] == 75:
        out_path = OUT_DIR / f"{name}.png"
        ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{out_path.as_posix()}"', pc)
        ue.log(f"[FEAST_SHOT] Captured {out_path}")
    elif state["step"] == 85:
        state["idx"] += 1
        if state["idx"] >= len(SHOTS):
            finish()
            return
        state["step"] = 0
        pawn.warp_to_galactic_body(list(ue.ArkGalacticBody)[SHOTS[state["idx"]][0]])


builtins.ark_gal_cb = ue.register_slate_post_tick_callback(tick)
