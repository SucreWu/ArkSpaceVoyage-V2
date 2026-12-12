"""Capture ES31 2160x1080 renders verifying:
1. Faithful S01 Sun (AIA 171Å + 3D coronal loops, HMI Photosphere, AIA 304Å);
2. Saturn 360° Ring Orbit (Default, Top-Down -72° over North Pole, and 640 km Far Zoom-Out!);
3. 4K .blend Textures & Real Scale Contrast (Jupiter vs Mars vs Mercury vs Neptune);
4. Live W×H render resolution readout in top HUD pill.
"""
import builtins
import os
from pathlib import Path
import unreal as ue

SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = Path(os.environ.get("ARK_HD_VERIFY_DIR", SAVED / "M0Checks/HD_Verify"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

SHOTS = [
    ("warp_solar", 0, None, "01_S01_Sun_AIA171_Faithful"),
    ("sun_band", 1, None, "02_S01_Sun_HMI_Photosphere"),
    ("sun_band", 2, None, "03_S01_Sun_AIA304_Chromosphere"),
    ("sun_band", 0, None, None),
    ("warp_solar", 9, None, "04_S10_Saturn_Default_360"),
    ("orbit", 0, (21000000.0, -35.0, -72.0), "05_S10_Saturn_TopDown_Rings"),
    ("orbit", 0, (64000000.0, -138.0, -25.0), "06_S10_Saturn_ZoomedOut_Far"),
    ("warp_solar", 6, None, "07_S07_Jupiter_4K_Giant"),
    ("warp_solar", 5, None, "08_S06_Mars_4K_Normal"),
    ("warp_solar", 1, None, "09_S02_Mercury_4K_Scale"),
    ("warp_solar", 11, None, "10_S12_Neptune_4K"),
]

world = ue.find_object(None, "/Game/Voyage/Maps/SolarSystem_Cruise.SolarSystem_Cruise")
pc = ue.GameplayStatics.get_player_controller(world, 0)
state = {"frame": 0, "idx": -1, "step": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_hd_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def trigger_step(idx):
    action, arg, extra, name = SHOTS[idx]
    pawn = pc.get_controlled_pawn()
    if not pawn:
        return
    if action == "warp_solar":
        body_enum = list(ue.ArkSolarBody)[arg]
        pawn.warp_to_solar_body(body_enum)
        ue.log(f"[HD_SHOT] Warped to {name} ({body_enum})")
    elif action == "sun_band":
        pawn.set_sun_band(int(arg))
        ue.log(f"[HD_SHOT] Sun band -> {arg}")
    elif action == "orbit" and extra is not None:
        dist_cm, yaw_deg, pitch_deg = extra
        pawn.set_inspect_distance_instant(float(dist_cm), float(yaw_deg), float(pitch_deg))
        ue.log(f"[HD_SHOT] Orbit instant dist={dist_cm/1e5:.0f}km yaw={yaw_deg} pitch={pitch_deg}")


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
    action, arg, extra, name = SHOTS[state["idx"]]
    if name is None:
        if state["step"] >= 6:
            state["idx"] += 1
            state["step"] = 0
            trigger_step(state["idx"])
        return

    if state["step"] == 90:
        out_path = OUT_DIR / f"{name}.png"
        ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{out_path}"', pc)
        ue.log(f"[HD_SHOT] Captured {out_path}")
    elif state["step"] == 102:
        state["idx"] += 1
        if state["idx"] >= len(SHOTS):
            finish()
            return
        state["step"] = 0
        trigger_step(state["idx"])


builtins.ark_hd_cb = ue.register_slate_post_tick_callback(tick)
