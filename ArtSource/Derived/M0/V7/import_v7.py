"""在 UE 编辑器中导入单组活动件，核对三个 LOD 与母源机构的全行程。"""
import math
from pathlib import Path

import unreal


SOURCE = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())) / "ArtSource/Derived/M0/V7"
DESTINATION = "/Game/Voyage/Ships/V7"


def import_sample():
    # 使用同一条 FBX 管线导入骨架、动作和后续 LOD。
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    options = unreal.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.import_as_skeletal = True
    options.import_animations = True
    options.import_mesh = True
    options.import_materials = True
    options.import_textures = False
    options.create_physics_asset = False
    # FBX 的长度元数据为米；UE 内部以厘米储存网格位置和动画位移。
    options.skeletal_mesh_import_data.convert_scene_unit = True
    options.anim_sequence_import_data.convert_scene_unit = True
    task = unreal.AssetImportTask()
    task.filename = str(SOURCE / "V7_RigSample_LOD0.fbx")
    task.destination_path = DESTINATION
    task.automated = True
    task.replace_existing = True
    task.options = options
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    assets = [unreal.EditorAssetLibrary.load_asset(path) for path in task.imported_object_paths]
    mesh, = [asset for asset in assets if isinstance(asset, unreal.SkeletalMesh)]
    editor = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for lod in (1, 2):
        imported = editor.import_lod(mesh, lod, str(SOURCE / f"V7_RigSample_LOD{lod}.fbx"))
        assert imported == lod, f"未能导入第 {lod} 档 LOD"
    assert editor.get_lod_count(mesh) == 3, "样本未包含三级 LOD"
    assert unreal.EditorAssetLibrary.save_directory(DESTINATION, only_if_is_dirty=False), "样本网格、骨架、材质或动画保存失败"


def verify():
    library = unreal.EditorAssetLibrary
    assets = [library.load_asset(path) for path in library.list_assets(DESTINATION)]
    mesh, = [asset for asset in assets if isinstance(asset, unreal.SkeletalMesh)]
    animation, = [asset for asset in assets if isinstance(asset, unreal.AnimSequence)]
    assert animation.get_editor_property("skeleton") == mesh.get_editor_property("skeleton"), "动画与样本网格未共用骨架"
    editor = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    assert editor.get_lod_count(mesh) == 3, "重载后缺少 LOD"
    vertex_counts = [editor.get_num_verts(mesh, index) for index in range(3)]
    assert vertex_counts[0] > vertex_counts[1] > vertex_counts[2] > 0, f"重载的三级 LOD 顶点数异常：{vertex_counts}"
    evaluator = unreal.AnimPoseExtensions
    options = unreal.AnimPoseEvaluationOptions()
    poses = [evaluator.get_anim_pose_at_time(animation, t, options) for t in (0.0, 0.5, 1.0, 2.0)]
    names = {str(name) for name in evaluator.get_bone_names(poses[0])}
    assert all(asset.get_path_name().isascii() for asset in assets), "样本包名含非 ASCII 字符"
    assert all(str(slot.material_slot_name).isascii() and slot.material_interface.get_name().isascii() for slot in mesh.materials), "样本材质或槽名含非 ASCII 字符"
    assert all(name.isascii() for name in names) and {"Root", "Petal", "Piston", "RetroDoor"} <= names, f"重载缺少活动骨骼：{names}"

    def transform(i, name):
        return evaluator.get_bone_pose(poses[i], name, unreal.AnimPoseSpaces.LOCAL)

    def rotation_delta(start, end, name):
        q = transform(start, name).rotation
        r = transform(end, name).rotation
        dot = abs(q.x*r.x + q.y*r.y + q.z*r.z + q.w*r.w)
        return math.degrees(2 * math.acos(min(dot, 1.0)))

    piston_travel = (transform(1, "Piston").translation - transform(0, "Piston").translation).length()
    petal_angle = rotation_delta(0, 1, "Petal")
    door_angle = rotation_delta(1, 2, "RetroDoor")
    assert abs(petal_angle - math.degrees(0.34)) < 0.3, f"喷瓣转角异常：{petal_angle}"
    assert abs(piston_travel - 225.0) < 1.0, f"活塞行程异常：{piston_travel} 厘米"
    assert abs(door_angle - 108.0) < 0.3, f"反推门转角异常：{door_angle}"
    assert rotation_delta(0, 1, "RetroDoor") < 0.3, "喷瓣开合时反推门错误联动"
    for bone in ("Petal", "RetroDoor"):
        assert rotation_delta(0, 3, bone) < 0.3, "机构未回到初始角度"
    assert (transform(3, "Piston").translation - transform(0, "Piston").translation).length() < 1.0, "活塞未复位"
    unreal.log(f"活动件样本验收通过：三级 LOD，喷瓣 {petal_angle:.2f} 度，活塞 {piston_travel:.2f} 厘米，反推门 {door_angle:.2f} 度")


if __name__ == "__main__":
    if "-VerifyV7" not in unreal.SystemLibrary.get_command_line().split():
        import_sample()
    verify()
