"""Capture ES31 2160x1080 renders for Solar Hero models + Infinite Zoom + One-Tap Reset + Collapsible HUD + True Fullscreen + 3-Tab Star Map."""
import builtins
import os
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = PROJECT / (os.getenv("ARK_FEAST_DIR") or SAVED / "M0Checks/FeastVerify")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    ("warp_solar", 0, None, "01_S01_Sun_171_Hero", 90),
    ("sun_band", 1, None, "02_S01_Sun_HMI_LimbLUT", 180),
    ("sun_band", 2, None, "03_S01_Sun_304_Prominences", 100),
    ("sun_band", 0, None, None, 6),
    ("warp_solar", 9, None, None, 10),
    ("collapse_hud", 1, None, "12_UX_Collapsed_HUD", 30),
    ("fullscreen", 1, None, "13_UX_TrueFullscreen_PureZeroUI", 380),
]

world = ue.find_object(None, "/Game/Voyage/Maps/SolarSystem_Cruise.SolarSystem_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_feast_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def trigger_step(idx):
    action, arg, extra, name, _ = SHOTS[idx]
    pawn = pc.get_controlled_pawn()
    if not pawn:
        return
    if action == "warp_solar":
        pawn.warp_to_solar_body(list(ue.ArkSolarBody)[arg])
    elif action == "sun_band":
        pawn.set_sun_band(int(arg))
    elif action == "orbit" and extra is not None:
        d, y, p = extra
        pawn.set_inspect_distance_instant(float(d), float(y), float(p))
    elif action == "reset_view":
        pawn.reset_active_view_to_initial()
    elif action == "collapse_hud":
        pc.set_hud_collapsed(bool(arg), bool(arg))
    elif action == "fullscreen":
        pc.set_fullscreen_mode(bool(arg))
    elif action == "starmap_extra":
        pc.set_star_map_tab(int(arg))
        pc.set_star_map_open(True)


def tick(_):
    state["frame"] += 1
    if state["frame"] < 260:
        return
    if state["idx"] == -1:
        state["idx"] = 0
        state["step"] = 0
        trigger_step(0)
        return
    state["step"] += 1
    _, _, _, name, wait_f = SHOTS[state["idx"]]
    if name is None:
        if state["step"] >= wait_f:
            state["idx"] += 1
            state["step"] = 0
            trigger_step(state["idx"])
        return
    if state["step"] == wait_f:
        out_path = OUT_DIR / f"{name}.png"
        ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{out_path.as_posix()}"', pc)
        ue.log(f"[FEAST_SHOT] Captured {out_path}")
    elif state["step"] == wait_f + 10:
        state["idx"] += 1
        if state["idx"] >= len(SHOTS):
            finish()
            return
        state["step"] = 0
        trigger_step(state["idx"])


builtins.ark_feast_cb = ue.register_slate_post_tick_callback(tick)
