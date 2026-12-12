"""从月舰 V7 母源派生单组活动件 FBX，并重导三档样本核对动作和权重。"""
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


OUTPUT = Path(__file__).resolve().parent
SOURCE = OUTPUT.parents[2] / "Blender" / "Vehicles" / "V01" / "月舰_V7.blend"
CONTROL = "月舰 · 坐标基准 +Y舰首 +Z舰背"
PARTS = {
    "中央主机·独立陶瓷矢量瓣01": "Petal",
    "中央主机·钛铬活塞推杆01": "Piston",
    "前向制动反推·右舷左翻盖门": "RetroDoor",
    "中央主机·青铜液压作动缸01": "Root",
    "中央主机·分瓣后隔热遮光环": "Root",
    "前向制动反推·右舷内凹机匣": "Root",
}
MATERIAL_IDS = {"石墨装甲": "MI_V7_GraphiteArmor", "银钛热蚀瓣唇": "MI_V7_TitaniumLip",
                "烧结碳陶矢量瓣": "MI_V7_CeramicPetal", "机匣深腔暗底": "MI_V7_Recess",
                "暗钛倒角外框": "MI_V7_TitaniumFrame", "拉丝青铜推杆缸体": "MI_V7_BronzeCylinder",
                "抛光钛铬活塞杆": "MI_V7_PistonRod", "切角八边深炭机匣": "MI_V7_Housing"}
LOD_RATIOS = (1.0, 0.60, 0.32)
CHECK_FRAMES = (1, 7, 13, 19, 25, 31, 37, 43, 49)
MOTION_TOLERANCE_M = 0.002


def read_source():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), use_scripts=False)
    scene = bpy.context.scene
    control = scene.objects[CONTROL]
    moving = {bone: scene.objects[name] for name, bone in PARTS.items() if bone != "Root"}
    poses = {}
    for frame in range(1, 50):
        step = (frame - 1) / 12
        control["主机矢量瓣展开度"] = max(0, min(1, step, 3 - step))
        control["前向反推舱门开合"] = max(0, min(1, step - 1, 4 - step))
        control.update_tag()
        bpy.context.view_layer.update()
        poses[frame] = {bone: part.matrix_world.copy() for bone, part in moving.items()}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    shapes = []
    probes = {}
    for name, bone in PARTS.items():
        part = scene.objects[name].evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(part, preserve_all_data_layers=True, depsgraph=depsgraph)
        mesh.transform(part.matrix_world)
        if part.matrix_world.to_3x3().determinant() < 0:
            mesh.flip_normals()
        shapes.append((bone, mesh))
        if bone != "Root":
            probes[bone] = [part.matrix_world @ Vector(part.bound_box[i]) for i in (0, 2, 5, 7)]
    for material in {m for _, mesh in shapes for m in mesh.materials}:
        material.name = MATERIAL_IDS[material.name.split("·")[-1].strip()]
    return poses, shapes, probes


def make_rig(scene, poses):
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new("V7_Smoke"))
    scene.collection.objects.link(rig)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    root = rig.data.edit_bones.new("Root")
    root.head, root.tail = (0, 0, 0), (0, 1, 0)
    for name, source_matrix in poses[1].items():
        bone = rig.data.edit_bones.new(name)
        # 骨枢放在实际铰点，静止轴与舰体系平行。母源铰链方向由烘焙的旋转保留。
        bone.head = source_matrix.translation
        bone.tail = bone.head + Vector((0, 30, 0))
        bone.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    scene.frame_start, scene.frame_end = 1, 49
    for frame, snapshot in poses.items():
        for name, current in snapshot.items():
            bone = rig.pose.bones[name]
            rest = bone.bone.matrix_local
            # 对父骨保持静止的刚件，把母源世界空间位移换算到自己的骨骼局部轴。
            local = rest.inverted() @ current @ poses[1][name].inverted() @ rest
            bone.location, bone.rotation_quaternion, bone.scale = local.decompose()
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame, group=name)
    rig.animation_data.action.name = "V7_PetalPiston_RetroDoor"
    scene.frame_set(1)
    return rig


def export_lod(scene, rig, shapes, level, ratio, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    pieces = []
    for bone, base_mesh in shapes:
        obj = bpy.data.objects.new("V7_" + bone, base_mesh.copy())
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        if ratio < 1:
            decimate = obj.modifiers.new("近中远档减面", "DECIMATE")
            decimate.ratio = ratio
            bpy.ops.object.modifier_apply(modifier=decimate.name)
        triangulate = obj.modifiers.new("导出三角面", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier=triangulate.name)
        if not obj.data.uv_layers:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(island_margin=0.02)
            bpy.ops.object.mode_set(mode="OBJECT")
        group = obj.vertex_groups.new(name=bone)
        group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
        pieces.append(obj)
    for piece in pieces:
        piece.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    mesh = pieces[0]
    mesh.name = f"V7_RigSample_LOD{level}"
    mesh.data.name = mesh.name
    mesh.parent = rig
    modifier = mesh.modifiers.new("单骨刚性绑定", "ARMATURE")
    modifier.object = rig
    rig.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(filepath), use_selection=True, object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.0, apply_scale_options="FBX_SCALE_UNITS",
        path_mode="AUTO", mesh_smooth_type="FACE",
    )
    bpy.data.objects.remove(mesh, do_unlink=True)


def verify(filepath, poses, probes):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(filepath), anim_offset=0.0)
    scene = bpy.context.scene
    rig, = [o for o in scene.objects if o.type == "ARMATURE"]
    mesh, = [o for o in scene.objects if o.type == "MESH"]
    assert all(m.name.isascii() for m in mesh.data.materials), "导出材质标识不稳定"
    required = {"Root", *probes}
    assert set(rig.data.bones.keys()) == required, "重导骨骼与预期不符"
    counts = dict.fromkeys(required, 0)
    for vertex in mesh.data.vertices:
        weights = [g for g in vertex.groups if g.weight > 0]
        assert len(weights) == 1 and abs(weights[0].weight - 1.0) < 1e-6, "发现非单骨刚性权重"
        counts[mesh.vertex_groups[weights[0].group].name] += 1
    assert min(counts.values()) > 0 and rig.animation_data and rig.animation_data.action, "有空骨或缺少动画"
    assert any(m.type == "ARMATURE" and m.object == rig for m in mesh.modifiers), "网格未绑定样本骨架"
    max_error = 0
    for frame in CHECK_FRAMES:
        scene.frame_set(frame)
        for name, points in probes.items():
            bone = rig.pose.bones[name]
            actual = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ rig.matrix_world.inverted()
            expected = poses[frame][name] @ poses[1][name].inverted()
            max_error = max(max_error, *((actual @ p - expected @ p).length for p in points))
    assert max_error <= MOTION_TOLERANCE_M, f"动作误差超过容差，实测 {max_error:.6f} 米"
    mesh.data.calc_loop_triangles()
    tris = len(mesh.data.loop_triangles)
    print(f"{filepath.name} 重导通过：{tris} 个三角面，{len(counts)} 根有效骨骼，动作最大偏差 {max_error:.6f} 米")
    return tris


def main():
    poses, shapes, probes = read_source()
    scene = bpy.data.scenes.new("V7 单组机构冒烟")
    scene.unit_settings.system = "METRIC"
    # UE 按厘米读取骨骼平移。将米制母源烘焙为厘米坐标，同时声明 FBX 的单位。
    scene.unit_settings.scale_length = 0.01
    to_cm = Matrix.Scale(100.0, 4)
    to_m = Matrix.Scale(0.01, 4)
    poses_cm = {frame: {name: to_cm @ pose @ to_m for name, pose in snapshot.items()}
                for frame, snapshot in poses.items()}
    for _, mesh in shapes:
        mesh.transform(to_cm)
    scene.render.fps = 24
    bpy.context.window.scene = scene
    rig = make_rig(scene, poses_cm)
    files = [OUTPUT / f"V7_RigSample_LOD{i}.fbx" for i in range(len(LOD_RATIOS))]
    for i, (ratio, filepath) in enumerate(zip(LOD_RATIOS, files)):
        export_lod(scene, rig, shapes, i, ratio, filepath)
    triangles = [verify(filepath, poses, probes) for filepath in files]
    assert triangles[0] > triangles[1] > triangles[2] > 0, "三级样本网格未逐级减少三角面"


if __name__ == "__main__":
    main()
