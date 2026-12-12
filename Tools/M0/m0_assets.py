"""将有米制参考的 GLB 导入关卡，并保留原节点名称。"""

import json
import struct
from pathlib import Path

import unreal as ue


PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
DERIVED = PROJECT / "ArtSource" / "Derived" / "M0"
REGISTRY = ue.get_editor_subsystem(ue.EditorAssetSubsystem)


def import_meshes(station, filename):
    source = DERIVED / station / f"{filename}.glb"
    # Interchange 会自动创建源文件同名目录，两关共享同一个地球包。
    group = "Shared" if (station, filename) == ("E06", "E06_Earth") else station
    base = f"/Game/Voyage/{group}"
    folder = f"{base}/{filename}"
    with source.open("rb") as stream:
        stream.seek(12)
        length, chunk_type = struct.unpack("<II", stream.read(8))
        if chunk_type != 0x4e4f534a:
            raise ValueError(f"网格缺少 glTF 资源表 {source}")
        doc = json.loads(stream.read(length))
    nodes = [node["name"] for node in doc["nodes"] if "mesh" in node]
    if not nodes:
        raise ValueError(f"没有可导入网格 {source}")
    # 单网格采用文件名，多网格采用各自的节点名。
    names = [filename] if len(nodes) == 1 else nodes
    meshes = [f"{folder}/StaticMeshes/{name}" for name in names]
    materials = [f"{folder}/Materials/{m['name']}" for m in doc.get("materials", [])]
    textures = [f"{folder}/Textures/{i['name']}" for i in doc.get("images", [])]
    required = meshes + materials + textures
    if not all(path.isascii() for path in required):
        raise ValueError(f"派生包标识含非 ASCII 字符 {source}")
    disk = [PROJECT / "Content" / (path.removeprefix("/Game/") + ".uasset") for path in required]
    if any(not path.is_file() or path.stat().st_mtime < source.stat().st_mtime for path in disk):
        task = ue.AssetImportTask()
        task.filename = str(source)
        task.destination_path = base
        task.automated = True
        task.replace_existing = True
        task.save = True
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        if not task.imported_object_paths:
            raise RuntimeError(f"导入失败 {source}")
    missing = [asset for asset in required if not REGISTRY.does_asset_exist(asset)]
    if missing:
        raise RuntimeError(f"导入资产不齐全 {missing}")
    assets = [REGISTRY.load_asset(path) for path in meshes]
    editor = ue.get_default_object(ue.StaticMeshEditorSubsystem)
    for mesh in assets:
        # 移动端使用原模型的 LOD0，默认 Nanite 后备网格会改变轮廓和取证三角形。
        settings = editor.get_nanite_settings(mesh)
        if settings.enabled:
            settings.enabled = False
            editor.set_nanite_settings(mesh, settings, True)
            if not REGISTRY.save_loaded_asset(mesh, False):
                raise RuntimeError(f"移动端 LOD0 保存失败 {mesh.get_name()}")
    return assets


def verify_voyage_packages():
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(True)
    registry.scan_paths_synchronous(["/Game/Voyage"], True)
    entries = {str(a.package_name): a for a in registry.get_assets_by_path("/Game/Voyage", recursive=True)}
    options = ue.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                include_hard_package_references=True,
                                                include_searchable_names=True,
                                                include_soft_management_references=True,
                                                include_hard_management_references=True)
    earth = "/Game/Voyage/Shared/E06_Earth/StaticMeshes/E06_Earth"
    shared_by = {str(p) for p in registry.get_referencers(earth, options)}
    expected_maps = {"/Game/Voyage/Maps/E04_Mooring", "/Game/Voyage/Maps/E06_Ridge"}
    if not expected_maps.issubset(shared_by):
        raise RuntimeError(f"地球未被两张关卡直接共享 {shared_by}")
    slot_count = 0
    for path, entry in entries.items():
        parts = path.split("/")
        if not path.isascii() or any(a == b for a, b in zip(parts, parts[1:])) or entry.is_redirector():
            raise RuntimeError(f"发现旧包名或重定向 {path}")
        for dependency in registry.get_dependencies(path, options):
            name = str(dependency)
            if name.startswith("/Game/Voyage/") and name not in entries:
                raise RuntimeError(f"关卡或资源引用了缺失包 {path} -> {name}")
        cls = str(entry.asset_class_path.asset_name)
        if cls == "Texture2D":
            tex = entry.get_asset()
            w = tex.blueprint_get_size_x()
            h = tex.blueprint_get_size_y()
            # 高清天体与银河穹顶硬门禁：杜绝后续再次混入 1024x512 糊图、开启流送降级或低压缩质量。
            if path.startswith("/Game/Voyage/Shared/EarthHD/") or path.startswith("/Game/Voyage/Shared/Sky/"):
                if w < 2048:
                    raise RuntimeError(f"核心天体/星穹贴图分辨率不足 2048px：{path} ({w}x{h})")
                if not tex.get_editor_property("never_stream"):
                    raise RuntimeError(f"核心天体/星穹贴图未关闭流送降级(never_stream)：{path}")
                if tex.get_editor_property("compression_quality") != ue.TextureCompressionQuality.TCQ_HIGHEST:
                    raise RuntimeError(f"核心天体/星穹贴图未设最高压缩质量(TCQ_HIGHEST)：{path}")
            elif "/E06_Earth/Textures/" in path and w < 2048:
                raise RuntimeError(f"E06 共享地球贴图不得低于 2048px：{path} ({w}x{h})")
            elif (
                path.startswith("/Game/Voyage/Solar/S12_Neptune")
                or path.startswith("/Game/Voyage/Galactic/")
                or path.startswith("/Game/Voyage/Extragalactic/")
            ):
                if "_Normal" not in path and tex.get_editor_property("compression_settings") == ue.TextureCompressionSettings.TC_NORMALMAP:
                    raise RuntimeError(f"天体颜色贴图被误设为了 TC_NORMALMAP（会导致变黄）：{path}")
            continue
        if cls not in {"StaticMesh", "SkeletalMesh"}:
            continue
        mesh = entry.get_asset()
        if cls == "StaticMesh" and ue.get_default_object(ue.StaticMeshEditorSubsystem).get_nanite_settings(mesh).enabled:
            raise RuntimeError(f"移动网格仍启用 Nanite 后备简化 {path}")
        slots = mesh.static_materials if cls == "StaticMesh" else mesh.materials
        for slot in slots:
            if not str(slot.material_slot_name).isascii():
                raise RuntimeError(f"网格含非 ASCII 材质槽 {path}")
            if slot.material_interface and not slot.material_interface.get_path_name().isascii():
                raise RuntimeError(f"网格引用了非 ASCII 材质 {path}")
        slot_count += len(slots)
    # 校验无额外 DeviceProfiles 降画质配置，且 DefaultEngine.ini 保持最高 ASTC 4x4 与硬件 MSAA。
    if (PROJECT / "Config" / "DefaultDeviceProfiles.ini").exists():
        raise RuntimeError("不得新增 DefaultDeviceProfiles.ini，默认由代码强制屏幕原生分辨率与最高画质")
    engine_ini = (PROJECT / "Config" / "DefaultEngine.ini").read_text(encoding="utf-8")
    for required_line in ("r.Mobile.AntiAliasing=3", "r.MSAACount=4", "r.Mobile.FloatPrecisionMode=1", "DefaultASTCQualityBySize=4"):
        if required_line not in engine_ini:
            raise RuntimeError(f"DefaultEngine.ini 缺少最高画质强制项：{required_line}")
    ue.log(f"航行资源引用与高清画质门禁复核通过，共 {len(entries)} 个包、{slot_count} 个网格材质槽，地球已共享")


if __name__ == "__main__":
    verify_voyage_packages()
