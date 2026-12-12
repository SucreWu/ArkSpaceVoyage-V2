"""捕获 UE 5.8.4 真实游戏窗口渲染帧（含完整中文 Slate HUD 与拉近放大特写），供打包前目视复核。"""

import builtins
import os
from pathlib import Path
import unreal as ue


OUT_DIR = Path(os.environ.get("ARK_PREVIEW_DIR", Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) / "Saved/Preview"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
MAP_NAME = os.environ.get("ARK_PREVIEW_MAP", "E04_Mooring")
world = ue.find_object(None, f"/Game/Voyage/Maps/{MAP_NAME}.{MAP_NAME}")
controller = ue.GameplayStatics.get_player_controller(world, 0)
frame = {"n": 0}


def finish():
    ue.unregister_slate_post_tick_callback(builtins.ark_preview_cb)
    ue.SystemLibrary.execute_console_command(world, "quit", controller)


def tick(_):
    frame["n"] += 1
    n = frame["n"]
    if n == 35:
        ue.SystemLibrary.execute_console_command(
            world, f'Shot ShowUI filename="{OUT_DIR / (MAP_NAME + "_HUD.png")}"', controller
        )
    elif n == 50 and MAP_NAME == "E04_Mooring":
        pawn = controller.get_controlled_pawn()
        if pawn and hasattr(pawn, "set_inspect_distance_instant"):
            # 模拟玩家双指捏合放大至 560 米近距离端详月舰生态廊与石墨装甲
            pawn.set_inspect_distance_instant(56000.0, -112.0, -19.0)
    elif n == 70 and MAP_NAME == "E04_Mooring":
        ue.SystemLibrary.execute_console_command(
            world, f'Shot ShowUI filename="{OUT_DIR / (MAP_NAME + "_Zoomed.png")}"', controller
        )
    elif n >= 88:
        finish()


builtins.ark_preview_cb = ue.register_slate_post_tick_callback(tick)
