"""将天王星的宽尘环表现为半透明微粒带，沿半径调制疏密。"""
import sys
from pathlib import Path
import unreal as ue

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_common import _connect, _connect_prop, _get_or_create_mat, REGISTRY

mat,_ = _get_or_create_mat("/Game/Voyage/Solar/Materials","M_UranusDust")
lib = ue.MaterialEditingLibrary
lib.delete_all_material_expressions(mat)
mat.set_editor_property("blend_mode",ue.BlendMode.BLEND_TRANSLUCENT)
mat.set_editor_property("shading_model",ue.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided",True)
color = lib.create_material_expression(mat,ue.MaterialExpressionConstant3Vector,-300,-150)
color.set_editor_property("constant",ue.LinearColor(0.42,0.48,0.55,1))
_connect_prop(lib,color,"",ue.MaterialProperty.MP_EMISSIVE_COLOR)
wp = lib.create_material_expression(mat,ue.MaterialExpressionWorldPosition,-1060,150)
local = lib.create_material_expression(mat,ue.MaterialExpressionTransformPosition,-800,150)
local.set_editor_property("transform_source_type",ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
local.set_editor_property("transform_type",ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
_connect(lib,wp,"",local,"")
band = lib.create_material_expression(mat,ue.MaterialExpressionCustom,-450,150)
band.set_editor_property("description","环带透光率")
band.set_editor_property("output_type",ue.CustomMaterialOutputType.CMOT_FLOAT1)
pin=ue.CustomInput()
pin.set_editor_property("input_name","LocalPos")
band.set_editor_property("inputs",[pin])
band.set_editor_property("code","""
float r = length(LocalPos * 0.01);
if (r < 12.0) return 0.045;
float bands = 0.48 + 0.26 * sin(r*23.0) + 0.12 * sin(r*61.0) + 0.09*sin(r*7.0);
return (0.15 + bands * 0.28) * (1.0 - 0.71*smoothstep(21.0,28.0,r));
""")
_connect(lib,local,"",band,"LocalPos")
_connect_prop(lib,band,"",ue.MaterialProperty.MP_OPACITY)
lib.recompile_material(mat)
if not REGISTRY.save_loaded_asset(mat,False):
    raise RuntimeError("天王星尘环材质保存失败")
ue.log("天王星尘环材质已生成")
