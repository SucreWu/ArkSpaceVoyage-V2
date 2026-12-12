"""从已保存的 UE 静态网格读回实际 LOD0 的三角与 UV0，并导出材质使用的源纹理。"""

import hashlib
import json
import os
import struct
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_moonship_hull import render_geometry, shape_counts


BASE = "/Game/Voyage/E04/LayerSurveyHull"


def mesh_fingerprint(mesh):
    geometry = render_geometry(mesh)
    queries = ue.GeometryScript_MeshQueries
    faces, uv_faces = [], []
    get_uv = next(getattr(queries, method) for method in dir(queries) if method.replace("_", "") == "gettriangleuvs")
    triangle_ids = next(getattr(queries, method) for method in dir(queries) if method.replace("_", "") == "getnumtriangleids")
    for index in range(triangle_ids(geometry)):
        valid, a, b, c = queries.get_triangle_positions(geometry, index)
        if not valid:
            continue
        u, v, w, valid = get_uv(geometry, 0, index)
        if not valid:
            raise ValueError(f"{mesh.get_name()} 第 {index} 个三角缺少 UV0")
        points = [struct.pack("<fff", p.x, p.y, p.z) for p in (a, b, c)]
        mapped = [point + struct.pack("<ff", uv.x, uv.y) for point, uv in zip(points, (u, v, w))]
        faces.append(b"".join(sorted(points)))
        uv_faces.append(b"".join(sorted(mapped)))
    return {"triangles": len(faces), "geometry": hashlib.sha256(b"".join(sorted(faces))).hexdigest(),
            "uv_mapping": hashlib.sha256(b"".join(sorted(uv_faces))).hexdigest(), "collision": shape_counts(mesh)}


def main():
    output = Path(os.environ["ARK_SURFACE_READBACK"])
    output.mkdir(parents=True, exist_ok=True)
    registry = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    meshes = [ue.load_asset(path) for path in registry.list_assets(BASE + "/StaticMeshes", False, False)]
    results = {"meshes": {mesh.get_name(): mesh_fingerprint(mesh) for mesh in meshes}, "textures": []}
    if len(meshes) != 9:
        raise ValueError("实际舰体缺少应有的九组网格")
    for path in registry.list_assets(BASE + "/Textures", False, False):
        texture = ue.load_asset(path)
        name = texture.get_name()
        if name not in ("T_LS_Armor_BaseColor", "T_LS_Armor_Normal", "T_LS_Armor_ORM", "T_LS_MirrorCoating"):
            continue
        task = ue.AssetExportTask()
        task.object = texture
        task.exporter = ue.TextureExporterPNG()
        task.filename = str(output / (name + ".png"))
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        if not ue.Exporter.run_asset_export_task(task):
            raise ValueError("纹理源像素导出失败：" + name)
        results["textures"].append(name)
    if len(results["textures"]) != 4:
        raise ValueError("未能读回四张舰体纹理")
    (output / "surface.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    ue.log("已从正式 UE 资源读回舰体 LOD0 纹理映射和贴图源像素")


if __name__ == "__main__":
    main()
