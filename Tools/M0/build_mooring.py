import json
import sys
from pathlib import Path
import unreal as ue

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from build_earth_hd import ensure_earth_hd_materials, sun_to_dir_from_rotator
from build_maps import set_camera_lens
from build_skybox import spawn_space_environment
from layer_ship_maps import install_layer_ship, layer_selected, prototype_light_positions, prototype_parts
from m0_assets import DERIVED, import_meshes
from m0_collision import configure_collision


def vector(values):
    return ue.Vector(*values)


actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
levels = ue.EditorLoadingAndSavingUtils
assets = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
world = levels.new_blank_map(False)
materials_path = "/Game/Voyage/Mooring/Materials"
map_path = "/Game/Voyage/Maps/E04_Mooring"
assets.make_directory(materials_path)


def material(name, color, metallic=0.65, roughness=0.38, glow=False):
    item_path = materials_path + "/" + name
    result = assets.load_asset(item_path) if assets.does_asset_exist(item_path) else None
    if result is None:
        result = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            name, materials_path, ue.Material, ue.MaterialFactoryNew()
        )
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(result)
    node = lib.create_material_expression(result, ue.MaterialExpressionConstant3Vector, -300, 0)
    node.set_editor_property("constant", ue.LinearColor(*color, 1))
    if glow:
        result.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
        lib.connect_material_property(node, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        result.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
        lib.connect_material_property(node, "", ue.MaterialProperty.MP_BASE_COLOR)
        m_node = lib.create_material_expression(result, ue.MaterialExpressionConstant, -300, 140)
        m_node.set_editor_property("r", metallic)
        lib.connect_material_property(m_node, "", ue.MaterialProperty.MP_METALLIC)
        r_node = lib.create_material_expression(result, ue.MaterialExpressionConstant, -300, 240)
        r_node.set_editor_property("r", roughness)
        lib.connect_material_property(r_node, "", ue.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(result)
    if not assets.save_loaded_asset(result, False):
        raise RuntimeError("材质保存失败：" + item_path)
    return result


panel = material("M_ThermalPanel", (0.035, 0.11, 0.22), metallic=0.55, roughness=0.28)
white = material("M_NavigationWhite", (1.8, 2.7, 3.2), glow=True)
mesh_sphere = ue.load_asset("/Engine/BasicShapes/Sphere")


def mesh(label, location, shape, size, surface, rotation=None):
    actor = actors.spawn_actor_from_class(ue.StaticMeshActor, vector(location), rotation or ue.Rotator())
    actor.set_actor_label(label)
    actor.set_actor_scale3d(vector(tuple(value / 100.0 for value in size)))
    component = actor.static_mesh_component
    component.set_static_mesh(shape)
    component.set_material(0, surface)
    return actor


dock_file = "LayerSurveyDocking.json" if layer_selected() else "V7_Docking.json"
dock = json.loads((DERIVED / "E04" / dock_file).read_text(encoding="utf-8"))
x, z, y = dock["dock"]["gltf_point_m"]
dock_face = (x * 100, y * 100, z * 100)
dock_x, dock_y, deck_z = dock_face
tip_y = dock_y - 300
base_y = -28500
bridge = (vector((dock_x, base_y, deck_z)), vector((dock_x, tip_y, deck_z)))

# 1. 深空银河全景穹顶（半径 >1,000 km，支持绕地球 360° 超远距缩放永不裁剪）+ SkyLight 环境反射 + 全局后处理。
spawn_space_environment(
    actors,
    sky_scale=2400000.0,
    sky_rotation=ue.Rotator(pitch=18.0, yaw=142.0, roll=26.0),
    skylight_intensity=2.4,
    skylight_color=(0.76, 0.88, 1.0),
    lower_hemi_color=(0.06, 0.085, 0.14),
    exposure_bias=0.55,
    bloom_intensity=0.45,
)

# 2. 高保真移动版「月舰 V7」（设 Movable 以支持左手摇杆实时驾驶航行；初始停泊于原点保持净空验收不变）。
for part in prototype_parts():
    configure_collision(part, "E04_Moonship", bridge)
    actor = actors.spawn_actor_from_class(ue.StaticMeshActor, vector((0, 0, 0)))
    actor.set_actor_label(part.get_name())
    actor.set_editor_property("tags", ["E04_Moonship", part.get_name()])
    actor.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
    actor.static_mesh_component.set_static_mesh(part)
    actor.static_mesh_component.set_collision_profile_name("BlockAll")

# 4. 真实近地轨道尺度 4K 多壳层地球（直径 56 km ≈ 96 倍月舰翼展，地表距母港 34 km，彻底消除“小弹珠”失真比例）。
#    共享 /Game/Voyage/Shared/E06_Earth 128x64 平滑球网格 + 4K 地表/海洋镜面 + 2K 悬浮 MODIS 云盖 + 日侧瑞利蓝大气光晕。
sun_pitch, sun_yaw = -36.0, 48.0
mat_earth_surf, mat_earth_clouds, mat_earth_atmos = ensure_earth_hd_materials(
    sun_to_dir=sun_to_dir_from_rotator(sun_pitch, sun_yaw)
)
earth_shape, = import_meshes("E06", "E06_Earth")
earth_center = (5313000.0, 3193000.0, -155000.0)
earth_rot = ue.Rotator(pitch=14.0, yaw=-28.0, roll=22.0)

earth = actors.spawn_actor_from_class(ue.StaticMeshActor, vector(earth_center), earth_rot)
earth.set_actor_label("E04_EarthOrbital")
earth.set_editor_property("tags", ["E04_EarthOrbital", "EarthSurface"])
earth.set_actor_scale3d(ue.Vector(28000.0, 28000.0, 28000.0))
earth.static_mesh_component.set_static_mesh(earth_shape)
earth.static_mesh_component.set_material(0, mat_earth_surf)
earth.static_mesh_component.set_collision_profile_name("NoCollision")
earth.static_mesh_component.set_cast_shadow(False)
earth.static_mesh_component.set_editor_property("bounds_scale", 4.0)

earth_clouds = actors.spawn_actor_from_class(ue.StaticMeshActor, vector(earth_center), earth_rot)
earth_clouds.set_actor_label("E04_EarthClouds")
earth_clouds.set_editor_property("tags", ["E04_EarthClouds"])
earth_clouds.set_actor_scale3d(ue.Vector(28160.0, 28160.0, 28160.0))
earth_clouds.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
earth_clouds.static_mesh_component.set_static_mesh(earth_shape)
earth_clouds.static_mesh_component.set_material(0, mat_earth_clouds)
earth_clouds.static_mesh_component.set_collision_profile_name("NoCollision")
earth_clouds.static_mesh_component.set_cast_shadow(False)
earth_clouds.static_mesh_component.set_editor_property("bounds_scale", 4.0)

# 5. 保留航道侧标与净空检查使用的隐形锚点，泊位不布设站体和栈桥。
for x_pos in (-34000, 34000):
    for y_pos in (-17000, 0, 17000):
        beacon = mesh("外泊位航道侧标", (x_pos, y_pos, -2400), mesh_sphere, (140, 140, 140), white)
        beacon.static_mesh_component.set_collision_profile_name("NoCollision")
        beacon.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)

for tag, position in (
    ("E04_BridgeBase", (dock_x, base_y, deck_z)),
    ("E04_BridgeTip", (dock_x, tip_y, deck_z)),
    ("E04_DockFace", dock_face),
):
    point = actors.spawn_actor_from_class(ue.TargetPoint, vector(position))
    point.set_actor_label(tag)
    point.set_editor_property("tags", [tag])

# 6. 单主方向光（消除 Mobile Forward 多方向光竞争警告）+ 地球蓝调大范围反照点光 + 生态内港柔暖光晕。
sun = actors.spawn_actor_from_class(ue.DirectionalLight, vector((0, 0, 80000)), ue.Rotator(pitch=-36, yaw=48, roll=0))
sun.set_actor_label("太阳主光")
sun_comp = sun.get_component_by_class(ue.DirectionalLightComponent)
sun_comp.set_mobility(ue.ComponentMobility.MOVABLE)
sun_comp.set_editor_property("forward_shading_priority", 1)
sun_comp.set_intensity(4.8)
sun_comp.set_light_color(ue.LinearColor(1.0, 0.96, 0.90, 1.0))

earth_bounce = actors.spawn_actor_from_class(ue.PointLight, vector((110000, 90000, 12000)))
earth_bounce.set_actor_label("地球大气反照")
eb_comp = earth_bounce.get_component_by_class(ue.PointLightComponent)
eb_comp.set_mobility(ue.ComponentMobility.MOVABLE)
eb_comp.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
eb_comp.set_editor_property("use_inverse_squared_falloff", False)
eb_comp.set_editor_property("light_falloff_exponent", 1.2)
eb_comp.set_intensity(2.2)
eb_comp.set_attenuation_radius(280000.0)
eb_comp.set_light_color(ue.LinearColor(0.50, 0.76, 1.0, 1.0))
eb_comp.set_cast_shadows(False)

for idx, loc in enumerate(prototype_light_positions()):
    glow = actors.spawn_actor_from_class(ue.PointLight, vector(loc))
    glow.set_actor_label(f"生态长廊暖光_{idx}")
    glow.set_editor_property("tags", ["V7_HabitatLight"])
    pc = glow.get_component_by_class(ue.PointLightComponent)
    pc.set_mobility(ue.ComponentMobility.MOVABLE)
    pc.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
    pc.set_intensity(18.0)
    pc.set_attenuation_radius(19000.0)
    pc.set_light_color(ue.LinearColor(1.0, 0.72, 0.34, 1.0))
    pc.set_cast_shadows(False)

# 7. 舒展远中景初始视角（月舰约占屏宽 32%~36%，玩家可双指缩放贴壳或单指 360° 环绕）。
# 注意：不再对静态 CameraActor 启用 auto_activate_for_player，交由 AArkCameraPawn 自由控制。
eye = (-104000, -138000, 74000)
target = (0, -6500, 1000)
rotation = ue.MathLibrary.find_look_at_rotation(vector(eye), vector(target))
camera = actors.spawn_actor_from_class(ue.CameraActor, vector(eye), rotation)
camera.set_actor_label("近地外泊位观测机位")
camera.set_editor_property("tags", ["E04_DefaultView"])
set_camera_lens(camera, 46.0, 0.55)

start = actors.spawn_actor_from_class(ue.PlayerStart, vector(eye), rotation)
start.set_actor_label("外泊位观测起点")

install_layer_ship(world, "E04_Mooring")
if not levels.save_map(world, map_path):
    raise RuntimeError("近地母港地图保存失败。")
ue.log("近地母港已保存，地图内含 {} 个演员。".format(len(actors.get_all_level_actors())))
