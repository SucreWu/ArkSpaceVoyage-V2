"""独立生成手机活动件验收图，三列在同一时刻分别显示一级、二级与三级几何。"""
from pathlib import Path
import sys

import unreal as ue


PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools/M0"))
from build_maps import set_camera_lens


RIG = "/Game/Voyage/Ships/V7/V7_RigSample_LOD0"
MAP = "/Game/Voyage/Maps/M0_RigCheck"
ASSETS = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)


def inspection_material(name, color=None, emission=None, backdrop=False):
    folder = "/Game/Voyage/RigCheck"
    path = folder + "/" + name
    lib = ue.MaterialEditingLibrary
    material = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if not material:
        ASSETS.make_directory(folder)
        material = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
        if color is None and emission is None:
            material.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
            zero = lib.create_material_expression(material, ue.MaterialExpressionConstant)
            lib.connect_material_property(zero, "", ue.MaterialProperty.MP_OPACITY_MASK)
        else:
            if backdrop:
                material.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
            for value, channel in ((color, ue.MaterialProperty.MP_BASE_COLOR), (emission, ue.MaterialProperty.MP_EMISSIVE_COLOR)):
                if value is None:
                    continue
                node = lib.create_material_expression(material, ue.MaterialExpressionConstant3Vector)
                node.set_editor_property("constant", ue.LinearColor(*value, 1))
                lib.connect_material_property(node, "", channel)
    if not backdrop:
        material.set_editor_property("used_with_skeletal_mesh", True)
    lib.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError(f"验收材质未保存 {path}")
    return material


def instance(mesh, animation, lod, role, focus, anchor, scale, yaw, strengths):
    # 将相距数百米的舰艉联动件与舰艏反推门分别移入同一画幅；部件内部仍使用原骨架。
    rotation = ue.Rotator(pitch=14, yaw=yaw)
    translated = anchor - rotation.quaternion().rotate_vector(focus * scale)
    actor = ACTORS.spawn_actor_from_class(ue.SkeletalMeshActor, translated, rotation)
    actor.set_actor_scale3d(ue.Vector(scale, scale, scale))
    actor.set_actor_label(f"{role}_LOD{lod}")
    actor.set_editor_property("tags", [role, f"RigLOD{lod}"])
    component = actor.skeletal_mesh_component
    component.set_skeletal_mesh_asset(mesh)
    component.set_forced_lod(lod + 1)
    component.override_animation_data(animation, True, True, 0.0, 1.0)
    component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    component.set_editor_property("visibility_based_anim_tick_option", ue.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    for slot, surface in strengths.items():
        index = component.get_material_index(slot)
        if index < 0:
            raise RuntimeError(f"样本缺少材质槽 {slot}")
        component.set_material(index, surface)


def label(text, position, size):
    actor = ACTORS.spawn_actor_from_class(ue.TextRenderActor, position, ue.Rotator(yaw=180))
    actor.set_actor_label(text)
    comp = actor.get_component_by_class(ue.TextRenderComponent)
    comp.set_text(text)
    comp.set_world_size(size)
    comp.set_horizontal_alignment(ue.HorizTextAligment.EHTA_CENTER)
    comp.set_text_render_color(ue.Color(224, 236, 242, 255))


def main():
    world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    mesh, animation = ASSETS.load_asset(RIG), ASSETS.load_asset(RIG + "_Anim")
    if not mesh or not animation:
        raise RuntimeError("V7 活动件或原动画未导入")
    hidden = inspection_material("M_RigCutaway")
    amber = inspection_material("M_RigAmber", (0.68, 0.26, 0.055), (0.24, 0.07, 0.012))
    silver = inspection_material("M_RigRod", (0.32, 0.70, 0.81), (0.055, 0.16, 0.20))
    casing = inspection_material("M_RigCasing", (0.20, 0.24, 0.28), (0.025, 0.035, 0.045))
    backdrop = inspection_material("M_RigBackdrop", emission=(0.013, 0.020, 0.027), backdrop=True)
    wall = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(340, 0, 0))
    wall.set_actor_label("RigCheckBackdrop")
    wall.set_actor_scale3d(ue.Vector(0.1, 24, 16))
    wall.static_mesh_component.set_static_mesh(ue.load_asset("/Engine/BasicShapes/Cube"))
    wall.static_mesh_component.set_material(0, backdrop)
    wall.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    for lod, tri in enumerate((800, 477, 253)):
        y = (lod - 1) * 285
        instance(mesh, animation, lod, "RigEngine", ue.Vector(-1570, 18900, 115),
                 ue.Vector(0, y, 91), 0.105, 49,
                 {"MI_V7_Recess": hidden, "MI_V7_PistonRod": silver, "MI_V7_CeramicPetal": amber,
                  "MI_V7_Housing": casing, "MI_V7_TitaniumFrame": casing})
        instance(mesh, animation, lod, "RigDoor", ue.Vector(28650, -4580, 530),
                 ue.Vector(0, y, -97), 0.265, -122, {"MI_V7_GraphiteArmor": amber, "MI_V7_Recess": casing,
                                       "MI_V7_Housing": casing, "MI_V7_TitaniumFrame": silver})
        label(f"LOD {lod}  /  {tri}", ue.Vector(-12, y, 192), 24)
    for rot, energy, color in ((ue.Rotator(pitch=-38, yaw=35), 4.0, (1.0,0.93,0.82)),
                               (ue.Rotator(pitch=-22, yaw=-130), 2.6, (0.65,0.83,1.0))):
        light = ACTORS.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(), rot)
        light.light_component.set_intensity(energy)
        light.light_component.set_light_color(ue.LinearColor(*color,1))
        light.light_component.set_cast_shadows(False)
    camera = ACTORS.spawn_actor_from_class(ue.CameraActor, ue.Vector(-1320, 0, 0))
    camera.set_actor_label("RigCheckCamera")
    camera.set_editor_property("tags", ["RigCheckCamera"])
    set_camera_lens(camera, 41, 0.35)
    ACTORS.spawn_actor_from_class(ue.PlayerStart, ue.Vector(-1320, 0, 0))
    if not ue.EditorLoadingAndSavingUtils.save_map(world, MAP):
        raise RuntimeError("验收关卡未保存")
    ue.log("活动件验收图已保存，三列使用原网格、骨架和循环动画")


if __name__ == "__main__":
    main()
