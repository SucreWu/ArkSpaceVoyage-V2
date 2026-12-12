"""Capture ES31 2160x1080 renders for all 8 True-3D Extragalactic Galaxies (X01–X07, X09)."""
import builtins
import os
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = PROJECT / (os.getenv("ARK_FEAST_DIR") or SAVED / "M0Checks/FeastVerify")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    (0, "22_X01_Andromeda_3D"),
    (1, "23_X02_Whirlpool_3D"),
    (2, "24_X03_Needle_3D"),
    (3, "25_X04_CigarM82_3D"),
    (4, "26_X05_LMC_3D"),
    (5, "27_X06_Antennae_3D"),
    (6, "28_X07_CentaurusA_3D"),
    (7, "29_X09_SMACS0723_3D"),
]

world = ue.find_object(None, "/Game/Voyage/Maps/Extragalactic_Cruise.Extragalactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_ext_cb)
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
        pawn.warp_to_extragalactic_body(list(ue.ArkExtragalacticBody)[SHOTS[0][0]])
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
        pawn.warp_to_extragalactic_body(list(ue.ArkExtragalacticBody)[SHOTS[state["idx"]][0]])


builtins.ark_ext_cb = ue.register_slate_post_tick_callback(tick)
