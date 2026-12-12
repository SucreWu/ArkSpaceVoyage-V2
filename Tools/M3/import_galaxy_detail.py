"""更新河外巡航的体积图集和对应光度、尘带参数，保持原关卡引用。"""
import json
from pathlib import Path
import sys
import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "M1"))
from m1_common import (DERIVED_HERO36, REGISTRY, ensure_astro_volume_instance,
                       ensure_astro_volume_master_material, import_volume_atlas_png)


def main():
    source = DERIVED_HERO36 / "Vol3D"
    folder = "/Game/Voyage/Extragalactic/Vol3D"
    metadata = json.loads((source / "vol3d_meta.json").read_text(encoding="utf-8"))
    master = REGISTRY.load_asset("/Game/Voyage/Shared/Materials/M_AstroVolume3D_Master")
    if not master:
        raise RuntimeError("未找到体积主材质")
    for key in ("X03", "X04", "X01"):
        spec = metadata[key]
        path = source / spec["atlas"]
        tex = import_volume_atlas_png(path, folder, path.stem)
        size = (tex.blueprint_get_size_x(), tex.blueprint_get_size_y())
        if size != (2048, 2048) or tex.get_editor_property("srgb"):
            raise RuntimeError(f"{key} 体积图集参数异常，尺寸为 {size}")
        parent = ensure_astro_volume_master_material(tex, spiral=True) if key == "X01" else master
        ensure_astro_volume_instance(parent, "/Game/Voyage/Extragalactic/Materials",
                                     f"MI_Vol3D_{key}_{spec['name']}", tex, spec)
        ue.log(f"已更新河外细节 {key}，图集 {tex.get_path_name()}，尺寸 {size}")


if __name__ == "__main__":
    main()
