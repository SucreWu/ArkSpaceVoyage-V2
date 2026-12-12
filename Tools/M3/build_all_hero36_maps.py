"""单次 UE 5.8 编辑器会话依次升级共享 5.4K 地球贴图、构建太阳系 16 英雄高模关、银河系 12 真三维奇观关、河外 8 大星系关并执行全库高清硬门禁。"""

import sys
from pathlib import Path
import unreal as ue

ROOT = Path(__file__).resolve().parent.parent
for d in (ROOT / "M0", ROOT / "M1", ROOT / "M2", ROOT / "M3"):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

import build_earth_hd
import build_solar_system
import build_galactic_cruise
import build_extragalactic_cruise
import m0_assets


def main():
    ue.log("=== [1/5] Upgrading Shared EarthHD to Native 5400x2700 ===")
    build_earth_hd.ensure_earth_hd_materials()

    ue.log("=== [2/5] Building SolarSystem_Cruise (All 16 Blender Hero Models + 4K/5.4K/8K) ===")
    build_solar_system.main()

    ue.log("=== [3/5] Building Galactic_Cruise (All 12 True-3D Blender Wonders) ===")
    build_galactic_cruise.main()

    ue.log("=== [4/5] Building Extragalactic_Cruise (All 8 True-3D Extragalactic Galaxies) ===")
    build_extragalactic_cruise.main()

    ue.log("=== [5/5] Verifying Full Voyage Package & HD Quality Gate ===")
    m0_assets.verify_voyage_packages()
    ue.log("=== ALL 36 HERO MAPS BUILT AND VERIFIED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
