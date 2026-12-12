"""在 UE 5.8.4 Mobile ES31 2160x1080 真实运行态连拍太阳系与升级后的 S15/G04/X09 实景图（等着色器就绪后再拍）。"""

import builtins
import os
from pathlib import Path
import unreal as ue


SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = Path(os.environ.get("ARK_M1_PREVIEW_DIR", SAVED / "M0Checks/M1Previews"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
MAP_NAME = os.environ.get("ARK_M1_PREVIEW_MAP", "SolarSystem_Cruise")

world = ue.find_object(None, f"/Game/Voyage/Maps/{MAP_NAME}.{MAP_NAME}")
controller = ue.GameplayStatics.get_player_controller(world, 0)
frame = {"n": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_m1_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", controller)


def tick(_):
    frame["n"] += 1
    n = frame["n"]
    if n == 95:
        ue.SystemLibrary.execute_console_command(
            world, f'Shot ShowUI filename="{OUT_DIR / (MAP_NAME + "_V2.png")}"', controller
        )
    elif n >= 115:
        finish()


builtins.ark_m1_cb = ue.register_slate_post_tick_callback(tick)
