"""在 UE Python 命令行中只刷新 E01 共享贴图，不改写地图。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_skybox import import_starfield


if __name__ == "__main__":
    import_starfield()
