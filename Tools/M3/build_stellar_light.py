"""构建共享的移动端星点材质。每颗星以独立空间位置参与视差和遮挡。"""
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "M1"))
from m1_common import _connect, _connect_prop, _get_or_create_mat, REGISTRY


def build(regional=False):
    folder = "/Game/Voyage/Extragalactic/Materials"
    mat, _ = _get_or_create_mat(folder, "M_RegionStars" if regional else "M_StellarLight")
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    def node(name, x, y):
        return lib.create_material_expression(mat, getattr(ue, "MaterialExpression" + name), x, y)

    def shader(title, code, y, pins):
        custom = node("Custom", -480, y)
        custom.set_editor_property("code", code)
        custom.set_editor_property("description", title)
        custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
        inputs = []
        for pin in pins:
            inp = ue.CustomInput()
            inp.set_editor_property("input_name", pin)
            inputs.append(inp)
        custom.set_editor_property("inputs", inputs)
        for pin, source in pins.items():
            _connect(lib, source, "", custom, pin)
        return custom

    uv = node("TextureCoordinate", -940, 0)
    size = node("TextureCoordinate", -940, 170)
    size.set_editor_property("coordinate_index", 1)
    tint = node("VertexColor", -940, -250)
    offset = node("Subtract", -880, 370)
    _connect(lib, node("CameraPositionWS", -1220, 370), "", offset, "A")
    _connect(lib, node("WorldPosition", -1220, 570), "", offset, "B")
    # 远处星点保持细小，进入星盘才逐渐显出光晕，限制极亮星的投影面积。
    expand = shader("星芒投影", """
float d = max(length(Eye), 1.0);
float nearGlow = saturate(1550000.0 / d);
float angular = 0.00123 + nearGlow * nearGlow * 0.00172;
float extent = min(d, 13500000.0) * angular * min(SizeData.x, 1.52);
return float3((UV * 2.0 - 1.0) * extent, 0.0);
""", 220, {"UV": uv, "SizeData": size, "Eye": offset})
    transform = node("Transform", -190, 220)
    transform.set_editor_property("transform_source_type", ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_VIEW)
    transform.set_editor_property("transform_type", ue.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    _connect(lib, expand, "", transform, "")
    _connect_prop(lib, transform, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    pins = {"UV": uv, "SizeData": size, "Tint": tint}
    intensity = "SizeData.y"
    if regional:
        weight = node("ScalarParameter", -940, -420)
        weight.set_editor_property("parameter_name", "RegionMix")
        pins["Blend"] = weight
        intensity = "(abs(SizeData.y) * (SizeData.y < 0 ? Blend : (1.0 - Blend)) * 1.28)"
    light = shader("恒星亮核和衍射光晕", f"""
float2 q = UV * 2.0 - 1.0;
float r2 = dot(q,q);
float core = 1.6 * exp2(-23.0 * r2) + 0.13 * exp2(-7.0 * r2);
float ray = exp2(-24.0 * min(abs(q.x), abs(q.y))) * saturate(1.0-r2);
return Tint * {intensity} * (core + 0.09 * ray * saturate(SizeData.x-1.0)) * saturate(1.0-r2);
""", -180, pins)
    _connect_prop(lib, light, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError("星点材质保存失败")
    ue.log("星点材质已保存")


if __name__ == "__main__":
    build()
