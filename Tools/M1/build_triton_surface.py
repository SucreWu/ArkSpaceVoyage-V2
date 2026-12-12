"""导入校正后的海卫一观测底图，复用行星标准材质。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_common import DERIVED_HERO36, REGISTRY, ensure_hd_planet_material, import_png_hd


def build():
    folder = "/Game/Voyage/Solar/Materials"
    name = "T_S13_TritonClean"
    tex = import_png_hd(DERIVED_HERO36 / (name+".png"), folder, name, srgb=True, max_size=4096)
    if (tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (4096, 2048):
        raise RuntimeError("海卫一拼图未完整导入")
    mi = ensure_hd_planet_material(folder, "M_S13_Triton_Hero", tex, roughness=0.84)
    if mi.get_editor_property("parent") != REGISTRY.load_asset(folder+"/M_PlanetHD_Master"):
        raise RuntimeError("海卫一材质未切回标准行星材质")


if __name__ == "__main__":
    build()
