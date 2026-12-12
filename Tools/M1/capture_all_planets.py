"""Capture ES31 runtime renders of Panorama, open Star Map drawer, Sun, and all 8 planets in SolarSystem_Cruise."""
import builtins
import os
from pathlib import Path
import unreal as ue

SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = Path(os.environ.get("ARK_SOLAR_SHOT_DIR", SAVED / "M0Checks/SolarPlanets"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

# (action, arg, filename)
SHOTS = [
    ("warp", 16, "00_SolarOverview_Panorama"),
    ("starmap", True, "00b_StarMap_Unclipped"),
    ("starmap", False, None),
    ("warp", 0,  "S01_Sun"),
    ("warp", 1,  "S02_Mercury"),
    ("warp", 2,  "S03_Venus"),
    ("warp", 3,  "S04_Earth"),
    ("warp", 5,  "S06_Mars"),
    ("warp", 6,  "S07_Jupiter"),
    ("warp", 9,  "S10_Saturn"),
    ("warp", 10, "S11_Uranus"),
    ("warp", 11, "S12_Neptune"),
]

world = ue.find_object(None, "/Game/Voyage/Maps/SolarSystem_Cruise.SolarSystem_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_solar_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def trigger_step(idx):
    action, arg, name = SHOTS[idx]
    pawn = pc.get_controlled_pawn()
    if action == "warp" and pawn:
        body_enum = list(ue.ArkSolarBody)[arg]
        pawn.warp_to_solar_body(body_enum)
        ue.log(f"[SOLAR_SHOT] Warped to {name} ({body_enum})")
    elif action == "starmap":
        pc.set_star_map_open(bool(arg))
        ue.log(f"[SOLAR_SHOT] SetStarMapOpen({arg})")


def tick(_):
    state["frame"] += 1
    if state["frame"] < 75:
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
        ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{out_path}"', pc)
        ue.log(f"[SOLAR_SHOT] Captured {out_path}")
    elif state["step"] == 28:
        state["idx"] += 1
        if state["idx"] >= len(SHOTS):
            finish()
            return
        state["step"] = 0
        trigger_step(state["idx"])


builtins.ark_solar_cb = ue.register_slate_post_tick_callback(tick)
