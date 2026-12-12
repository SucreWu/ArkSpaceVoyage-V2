"""Capture ES31 2160x1080 runtime renders of Galactic Star Map tab + all 12 Milky Way Wonders (G01-G12)."""
import builtins
import os
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = PROJECT / (os.getenv("ARK_GALACTIC_SHOT_DIR") or SAVED / "M0Checks/GalacticWonders")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    ("warp", 11, "G12_SgrA_BlackHole"),
    ("starmap_tab", 1, "00_StarMap_GalacticTab"),
    ("starmap_close", 0, None),
    ("warp", 0,  "G01_Proxima"),
    ("warp", 1,  "G02_Sirius_DualBaseline"),
    ("warp", 2,  "G03_Pleiades_M45"),
    ("warp", 3,  "G04_Orion_M42"),
    ("warp", 4,  "G05_Crab_M1"),
    ("warp", 5,  "G06_Ring_M57"),
    ("warp", 6,  "G07_M13_Cluster"),
    ("warp", 7,  "G08_Pillars_M16"),
    ("warp", 8,  "G09_Horsehead_B33"),
    ("warp", 9,  "G10_Homunculus"),
    ("warp", 10, "G11_HLTau_Disk"),
]

world = ue.find_object(None, "/Game/Voyage/Maps/Galactic_Cruise.Galactic_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_gal_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def trigger_step(idx):
    action, arg, name = SHOTS[idx]
    pawn = pc.get_controlled_pawn()
    if action == "warp" and pawn:
        body_enum = list(ue.ArkGalacticBody)[arg]
        pawn.warp_to_galactic_body(body_enum)
        ue.log(f"[GAL_SHOT] Warped to {name} ({body_enum})")
    elif action == "starmap_tab":
        pc.set_star_map_tab(int(arg))
        pc.set_star_map_open(True)
    elif action == "starmap_close":
        pc.set_star_map_open(False)


def tick(_):
    state["frame"] += 1
    if state["frame"] < 130:
        return
    if state["idx"] == -1:
        state["idx"] = 0
        state["step"] = 0
        trigger_step(0)
        return

    state["step"] += 1
    action, arg, name = SHOTS[state["idx"]]
    if name is None:
        if state["step"] >= 4:
            state["idx"] += 1
            state["step"] = 0
            trigger_step(state["idx"])
        return

    if state["step"] == 18:
        out_path = OUT_DIR / f"{name}.png"
        ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{out_path.as_posix()}"', pc)
        ue.log(f"[GAL_SHOT] Captured {out_path}")
    elif state["step"] == 28:
        state["idx"] += 1
        if state["idx"] >= len(SHOTS):
            finish()
            return
        state["step"] = 0
        trigger_step(state["idx"])


builtins.ark_gal_cb = ue.register_slate_post_tick_callback(tick)
