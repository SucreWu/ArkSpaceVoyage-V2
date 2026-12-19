"""重开源文件，逐场景检查对象、外链、材质共享与 1.62 米光心。"""
import json
import os
from pathlib import Path

import bpy

art=Path(os.environ["ROOM_ART"])
out=Path(os.environ["ROOM_SAVE"])
report={"通过":False,"场景":{},"图像":[]}
bpy.ops.wm.open_mainfile(filepath=str(art/"SuspendedRooms.blend"),load_ui=False)
for img in bpy.data.images:
    if img.source=="FILE":
        if not img.packed_file:
            raise ValueError("图像未内嵌 "+img.name)
        report["图像"].append(img.name)
for scene in bpy.data.scenes:
    if scene.name=="装配零件库":
        continue
    shapes=[o for o in scene.objects if o.type=="MESH" and not o.hide_render]
    assert scene.camera and len(shapes)>2
    assert abs(scene.camera.location.z-162)<.02
    assert all(len(o.material_slots)==1 for o in shapes)
    assert all(len(o.data.uv_layers)>=1 for o in shapes)
    if scene.name=="值班室与生态室":
        assert sum("SM_Hydro" in o.data.name for o in shapes)==180
        assert sum(o.data.name=="SM_CR_Rack" for o in shapes)==6
    elif scene.name=="悬海观测室":
        assert {o.data.name for o in shapes}=={"SM_CR_Vista","SM_CR_Bay","SM_CR_Tram"}
    else:
        if scene.name=="机甲实验室":
            rig=next(o for o in shapes if o.data.name=="SM_CR_Rig")
            index=json.loads((art/"检修甲结构.json").read_text(encoding="utf8"))
            assert len(rig.data.loop_triangles)==index["三角形"] and abs(rig.dimensions.z-209.3)<.01
            assert rig.material_slots[0].material.name=="M_CR_Armor" and rig.data.has_custom_normals
            report["检修甲"]=index
        assert sum(o.data.name=="SM_CR_Shell" for o in shapes)==1
    report["场景"][scene.name]={"网格实例":len(shapes),"唯一网格":len({o.data for o in shapes}),"相机高度":scene.camera.location.z*.01}
assert len(report["场景"])==6
report["通过"]=True
print(report,flush=True)
(out/"重开装配.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
