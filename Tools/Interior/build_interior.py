"""在 UE 编辑器内生成悬海城客梯标尺、相框衬板和照片显示材质。"""
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "M1"))
from m1_common import _connect, _connect_prop, _get_or_create_mat, REGISTRY

LIB = ue.MaterialEditingLibrary
FOLDER = "/Game/Voyage/Interior"


def save(mat, output):
    _connect_prop(LIB, output, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError("舰内材质保存失败")


def material(name):
    mat, _ = _get_or_create_mat(FOLDER, name)
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    return mat


def room():
    """标尺和衬板共用顶点色与 UV0 亮度，和悬海城现有发光面保持一致。"""
    mat = material("M_Deck")
    paint = LIB.create_material_expression(mat, ue.MaterialExpressionVertexColor, -820, -110)
    uv = LIB.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 170)
    brightness = LIB.create_material_expression(mat, ue.MaterialExpressionComponentMask, -545, 170)
    for component in ("r", "g", "b", "a"):
        brightness.set_editor_property(component, component == "r")
    _connect(LIB, uv, "", brightness, "")
    linear = LIB.create_material_expression(mat, ue.MaterialExpressionMultiply, -545, -110)
    _connect(LIB, paint, "", linear, "A")
    _connect(LIB, paint, "", linear, "B")
    emission = LIB.create_material_expression(mat, ue.MaterialExpressionMultiply, -285, 0)
    _connect(LIB, linear, "", emission, "A")
    _connect(LIB, brightness, "", emission, "B")
    save(mat, emission)


def frame():
    mat = material("M_CabinPhoto")
    tex = LIB.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -450, 0)
    tex.set_editor_property("parameter_name", "Image")
    tex.set_editor_property("texture", REGISTRY.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    save(mat, tex)


room()
if os.getenv("ARK_DECK_ONLY") != "1":
    frame()
ue.log("舰内材质生成完毕")
