"""读取实际 UE 编辑器的静态网格和材质脚本接口，保留导入配置依据。"""
import os
import json
from pathlib import Path
import unreal as ue

d=Path(os.environ["ARK_REFIT_IMPORT"])
out={}
for name in ("StaticMeshEditorSubsystem","FbxStaticMeshImportData","FbxImportUI","StaticMesh","StaticMeshSourceModel",
             "Texture2D","TextureCompressionQuality","MaterialExpressionTransform","MaterialExpressionCustom",
             "MaterialExpressionTextureSample","MaterialSamplerType","MaterialEditingLibrary","Material","MeshDescription","StaticMeshDescription","EditorStaticMeshLibrary","AssetImportTask"):
    c=getattr(ue,name,None)
    out[name]=[i for i in dir(c) if not i.startswith("_")]
    (d/(name+".txt")).write_text(str(c.__doc__)+"\n"+"\n".join(i+" "+str(getattr(c,i).__doc__) for i in out[name]),encoding="utf-8")
(d/"完成.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
