"""Comprehensive UE 5.8 ES31 visual audit capture for all 12 upgraded 3D Volumetric Raymarching nebulae/galaxies + Solar polish (S12/S16)."""
import builtins
import os
import time
from pathlib import Path
import unreal as ue

MODE = os.environ.get("ARK_AUDIT_MAP", "Galactic")
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = SAVED / "M0Checks/Vol3D_Audit_ES31"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MAP_PATH = {
    "Galactic": "/Game/Voyage/Maps/Galactic_Cruise.Galactic_Cruise",
    "Extragalactic": "/Game/Voyage/Maps/Extragalactic_Cruise.Extragalactic_Cruise",
    "SolarPolish": "/Game/Voyage/Maps/SolarSystem_Cruise.SolarSystem_Cruise",
}[MODE]

world = ue.find_object(None, MAP_PATH)
pc = ue.GameplayStatics.get_player_controller(world, 0)

# Build shot list: (action_fn, shot_name, wait_sec_before_shot)
if MODE == "Galactic":
    gal_enums = list(ue.ArkGalacticBody)
    PLAN = [
        (lambda p: p.warp_to_galactic_body(gal_enums[4]), "01_G05_CrabM1_Vol3D_Front", 9.0),
        (lambda p: p.set_inspect_distance_instant(8800000.0, -35.0, -16.0), "02_G05_CrabM1_Vol3D_Orbit55", 1.5),
        (lambda p: p.set_inspect_distance_instant(1500000.0, -90.0, -4.0), "03_G05_CrabM1_Vol3D_Inside", 1.5),
        (lambda p: p.warp_to_galactic_body(gal_enums[3]), "04_G04_OrionM42_Vol3D", 2.0),
        (lambda p: p.warp_to_galactic_body(gal_enums[5]), "05_G06_RingM57_Vol3D", 2.0),
        (lambda p: p.warp_to_galactic_body(gal_enums[7]), "06_G08_Pillars_Vol3D", 2.0),
        (lambda p: p.warp_to_galactic_body(gal_enums[8]), "07_G09_Horsehead_Vol3D", 2.0),
        (lambda p: p.warp_to_galactic_body(gal_enums[9]), "08_G10_Homunculus_Vol3D", 2.0),
    ]
elif MODE == "Extragalactic":
    ext_enums = list(ue.ArkExtragalacticBody)
    PLAN = [
        (lambda p: p.warp_to_extragalactic_body(ext_enums[0]), "09_X01_Andromeda_Vol3D", 8.0),
        (lambda p: p.warp_to_extragalactic_body(ext_enums[2]), "10_X03_Needle_Vol3D", 2.0),
        (lambda p: p.warp_to_extragalactic_body(ext_enums[3]), "11_X04_CigarM82_Vol3D", 2.0),
        (lambda p: p.warp_to_extragalactic_body(ext_enums[4]), "12_X05_LMC_Vol3D", 2.0),
        (lambda p: p.warp_to_extragalactic_body(ext_enums[5]), "13_X06_Antennae_Vol3D", 2.0),
        (lambda p: p.warp_to_extragalactic_body(ext_enums[6]), "14_X07_CentaurusA_Vol3D", 2.0),
    ]
else:
    PLAN = [
        (lambda p: p.warp_to_solar_body(ue.ArkSolarBody.S12_NEPTUNE), "15_S12_Neptune_Clean", 5.0),
        (lambda p: p.warp_to_solar_body(ue.ArkSolarBody.S16_PLUTO), "16_S16_Pluto_Heart", 2.0),
    ]

state = {"t0": time.monotonic(), "idx": -1, "phase": "init", "phase_t": 0.0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_audit_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", pc)


def tick(_):
    now = time.monotonic()
    if now - state["t0"] < 2.5:
        return
    pawn = pc.get_controlled_pawn()
    if not pawn:
        return

    if state["phase"] == "init":
        ue.SystemLibrary.execute_console_command(world, "stat fps", pc)
        state["idx"] = 0
        PLAN[0][0](pawn)
        state["phase"] = "wait"
        state["phase_t"] = now
        return

    dt = now - state["phase_t"]
    if state["phase"] == "wait":
        _, name, wait_sec = PLAN[state["idx"]]
        if dt >= wait_sec:
            p = OUT_DIR / f"{name}.png"
            ue.SystemLibrary.execute_console_command(world, f'Shot ShowUI filename="{p.as_posix()}"', pc)
            ue.log(f"[VOL3D_AUDIT] Shot {p}")
            state["phase"] = "post_shot"
            state["phase_t"] = now
    elif state["phase"] == "post_shot":
        # Wait 0.6s after Shot so async screenshot writes BEFORE camera moves!
        if dt >= 0.6:
            state["idx"] += 1
            if state["idx"] >= len(PLAN):
                finish()
                return
            PLAN[state["idx"]][0](pawn)
            state["phase"] = "wait"
            state["phase_t"] = now


builtins.ark_audit_cb = ue.register_slate_post_tick_callback(tick)
