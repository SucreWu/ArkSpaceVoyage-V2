"""在 UE 内只刷新昴星团宽尘幕的四处引用和马头星云体积图集。"""
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "M1"))
from m1_common import DERIVED_HERO36, REGISTRY, import_png_hd, import_volume_atlas_png


SOURCE = DERIVED_HERO36 / "DustEdges"
PLEIADES = "/Game/Voyage/Galactic/G03_Pleiades/Textures"
VOLUME = "/Game/Voyage/Galactic/Vol3D"


def main():
    targets = [(PLEIADES, f"T_G03_Pleiades_{i:03d}{suffix}") for i in range(2) for suffix in ("", "1")]
    targets.append((VOLUME, "T_Vol3D_G09_Horsehead"))
    for folder, name in targets:
        if not (SOURCE / f"{name}.png").is_file() or not REGISTRY.does_asset_exist(f"{folder}/{name}"):
            raise RuntimeError(f"缺少已绑定的游戏贴图或烘焙文件 {name}")
    for folder, name in targets:
        path = SOURCE / f"{name}.png"
        if folder == VOLUME:
            size = 2048
            srgb = False
            tex = import_volume_atlas_png(path, folder, name)
        else:
            size = 512
            srgb = REGISTRY.load_asset(f"{folder}/{name}").get_editor_property("srgb")
            tex = import_png_hd(path, folder, name, srgb=srgb, max_size=size, addr_x=ue.TextureAddress.TA_CLAMP)
        actual = (tex.blueprint_get_size_x(), tex.blueprint_get_size_y())
        if actual != (size, size) or tex.get_editor_property("srgb") != srgb:
            raise RuntimeError(f"尘层贴图尺寸或颜色空间异常 {name}，尺寸为 {actual}")
        ue.log(f"已更新尘层贴图 {name}，尺寸 {size}，原有材质绑定保持不变")


if __name__ == "__main__":
    main()
