"""构建星云中心的发光核心；近距离按球面法线衰减，仅在原有恒星网格内显示。"""
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "M1"))
from m1_common import _connect, _connect_prop, _get_or_create_mat, REGISTRY


def build_core():
    mat, _ = _get_or_create_mat("/Game/Voyage/Galactic/Materials", "M_G05_PulsarCore")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    pins = {"NormalWS": ue.MaterialExpressionPixelNormalWS, "EyeWS": ue.MaterialExpressionCameraVectorWS}
    custom = lib.create_material_expression(mat, ue.MaterialExpressionCustom, -360, 0)
    custom.set_editor_property("description", "近景星核与柔光")
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", """
float a = saturate(abs(dot(NormalWS,EyeWS)));
float r2 = max(0.0,1-a*a);
float core = 7.0 * exp2(-49.0*r2);
float halo = (0.75*exp2(-7.0*r2) + 0.12) * a*a;
return core*float3(1.0,1.13,1.4) + halo*float3(0.42,0.68,1.38);
""")
    inputs = []
    for name in pins:
        inp = ue.CustomInput()
        inp.set_editor_property("input_name", name)
        inputs.append(inp)
    custom.set_editor_property("inputs", inputs)
    for i, (name, kind) in enumerate(pins.items()):
        _connect(lib, lib.create_material_expression(mat, kind, -700, 170*i), "", custom, name)
    _connect_prop(lib, custom, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError("星云核心材质保存失败")
    ue.log("已更新星云核心近景亮度")
    return mat


def main():
    from import_nebula_detail import make_master
    from m1_common import ensure_astro_volume_master_material
    build_core()
    gal = "/Game/Voyage/Galactic/Vol3D/"
    make_master(REGISTRY.load_asset(gal+"T_Nebula_G04"), REGISTRY.load_asset(gal+"T_NebulaRidges_G04"))
    ensure_astro_volume_master_material(REGISTRY.load_asset(gal+"T_Vol3D_G06_RingM57"))
    ue.log("已更新星云和星系的体积采样")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
