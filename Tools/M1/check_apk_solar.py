"""从安卓 ASTC 安装包列出太阳系各站的网格与贴图。"""
import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "Tools/M0"))
from verify_android_package import copy_member, list_cooked_packages

DEFAULT_APK = PROJECT / "Saved/Packages/M1_Playable/Android_ASTC/ArkSpaceVoyage-arm64.apk"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", nargs="?", type=Path, default=DEFAULT_APK, help="安卓安装包，默认读取 M1_Playable 归档")
    parser.add_argument("--engine", type=Path, default=os.getenv("UE_ROOT"), help="UE 安装根目录，默认使用 UE_ROOT 或 PATH")
    args = parser.parse_args()
    if not args.apk.is_file():
        parser.error(f"找不到安装包，请传入实际 APK 路径。当前路径为 {args.apk}")
    pak_tool = args.engine / "Engine/Binaries/Win64/UnrealPak.exe" if args.engine else shutil.which("UnrealPak")
    if not pak_tool or not Path(pak_tool).is_file():
        parser.error("找不到 UnrealPak，请通过 --engine 指定 UE 安装根目录，或设置 UE_ROOT、PATH。")

    with tempfile.TemporaryDirectory(prefix="ark-solar-") as temporary:
        scratch = Path(temporary)
        payload = scratch / "data.obb"
        with ZipFile(args.apk) as archive:
            copy_member(archive, "assets/main.obb.png", payload)
        with ZipFile(payload) as expansion:
            rows = list_cooked_packages(pak_tool, expansion, scratch)

    keys = ("/Voyage/Solar/", "S10_Saturn", "E06_Earth", "E04_EarthHD", "SolarSystem_Cruise")
    paths = [row["Filename"].strip() for row in rows if any(k in row["Filename"] for k in keys)]
    print(f"共找到 {len(paths)} 个已烘焙的太阳系资源")
    for i in range(1, 17):
        sid = f"S{i:02d}"
        hits = [p for p in paths if sid in p or (sid == "S04" and ("E06_Earth" in p or "E04_EarthHD" in p))]
        meshes = [Path(p).name for p in hits if "/StaticMeshes/" in p]
        texs = [Path(p).name for p in hits if "/Textures/" in p or Path(p).name.startswith("T_")]
        print(f"  {sid} 共 {len(hits):2d} 个文件，网格 {len(meshes)} 个 {meshes[:2]}，贴图 {len(texs)} 个 {texs[:2]}")


if __name__ == "__main__":
    main()
