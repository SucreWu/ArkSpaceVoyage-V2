"""将门牌文字图集导入悬海城，保留现有场景模型和全部基础材质。"""
from pathlib import Path
import unreal as ue


folder = "/Game/Voyage/Interior/SuspendedCity/Signs"
name = "T_CityWayfinding"
path = folder + "/" + name
source = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) / (
    "ArtSource/Blender/Interior/v019_Tide/Signs/" + name + ".png")
registry = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
if not source.is_file():
    raise RuntimeError("找不到悬海城门牌图集")
if not registry.does_directory_exist(folder):
    registry.make_directory(folder)
task = ue.AssetImportTask()
for key, value in dict(filename=source.as_posix(), destination_path=folder, destination_name=name,
                        automated=True, replace_existing=True, replace_existing_settings=True, save=False).items():
    task.set_editor_property(key, value)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
items = [str(item).split(".")[0] for item in task.get_editor_property("imported_object_paths")]
if items != [path]:
    raise RuntimeError("导入名称或数量异常 " + str(items))
tex = registry.load_asset(path)
if not tex or tex.blueprint_get_size_x() != 1024 or tex.blueprint_get_size_y() != 1024:
    raise RuntimeError("门牌图集尺寸应为 1024×1024")
for key, value in dict(compression_settings=ue.TextureCompressionSettings.TC_DEFAULT, srgb=True,
                       compression_no_alpha=True, compression_quality=ue.TextureCompressionQuality.TCQ_HIGH,
                       max_texture_size=1024, address_x=ue.TextureAddress.TA_CLAMP, address_y=ue.TextureAddress.TA_CLAMP,
                       mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE, never_stream=False).items():
    tex.set_editor_property(key, value)
if not registry.save_loaded_asset(tex, False):
    raise RuntimeError("门牌图集未保存")
ue.log("门牌导入成功，单图六块，共用城市既有自发光材质")
