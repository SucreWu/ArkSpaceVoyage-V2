"""在真实 UE Mobile ES31 2160x1080 游戏运行态下连拍 4K 轨道地球 + 月舰近摄 + K09 土星实景帧。"""

import builtins
import os
from pathlib import Path
import unreal as ue


SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
OUT_DIR = Path(os.environ.get("ARK_PREVIEW_DIR", SAVED / "M0Checks/HDScalePreviews"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
MAP_NAME = os.environ.get("ARK_PREVIEW_MAP", "E04_Mooring")

world = ue.find_object(None, f"/Game/Voyage/Maps/{MAP_NAME}.{MAP_NAME}")
controller = ue.GameplayStatics.get_player_controller(world, 0)
frame = {"n": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_hd_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", controller)


def tick(_):
    frame["n"] += 1
    n = frame["n"]
    pawn = controller.get_controlled_pawn() if controller else None
    if MAP_NAME == "E04_Mooring":
        if n == 35:
            ue.SystemLibrary.execute_console_command(
                world, f'Shot ShowUI filename="{OUT_DIR / "E04_Opening_HD.png"}"', controller
            )
        elif n == 48 and pawn and hasattr(pawn, "set_inspect_distance_instant"):
            # 正对 56 km 真实尺度 4K 轨道地球，检查地表/海洋镜面/云盖/瑞利蓝大气边缘
            pawn.set_inspect_distance_instant(215000.0, -148.0, -8.0)
        elif n == 70:
            ue.SystemLibrary.execute_console_command(
                world, f'Shot ShowUI filename="{OUT_DIR / "E04_EarthVista_HD.png"}"', controller
            )
        elif n == 82 and pawn and hasattr(pawn, "set_inspect_distance_instant"):
            # 420 m 近距观赏月舰 V7，检查清晰度、青铜拱肋与生态绿带
            pawn.set_inspect_distance_instant(42000.0, -112.0, -19.0)
        elif n == 104:
            ue.SystemLibrary.execute_console_command(
                world, f'Shot ShowUI filename="{OUT_DIR / "E04_ShipCloseup_HD.png"}"', controller
            )
        elif n >= 120:
            finish()
    else:
        if n == 35:
            ue.SystemLibrary.execute_console_command(
                world, f'Shot ShowUI filename="{OUT_DIR / (MAP_NAME + "_HD.png")}"', controller
            )
        elif n >= 55:
            finish()


builtins.ark_hd_cb = ue.register_slate_post_tick_callback(tick)
