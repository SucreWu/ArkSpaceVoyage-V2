"""将已验证的层界勘察舰绑定到四张实景关卡，保留站桥、星体和任务演员。"""

import json
import os
import struct
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m0_assets import DERIVED, REGISTRY, import_meshes


MAP_NAMES = ("E04_Mooring", "SolarSystem_Cruise", "Galactic_Cruise", "Extragalactic_Cruise")
BASE = "/Game/Voyage/E04/LayerSurveyHull/StaticMeshes/"
SELECTION = DERIVED / "E04/ActiveMoonship.json"


def layer_selected():
    if not SELECTION.is_file():
        return False
    name = json.loads(SELECTION.read_text(encoding="utf-8"))["model"]
    if name not in ("V7_CruiseHull", "LayerSurveyHull"):
        raise ValueError("未识别的主舰型号：" + name)
    return name == "LayerSurveyHull"


def prototype_parts():
    return () if layer_selected() else import_meshes("E04", "V7_CruiseHull")


def prototype_light_positions():
    return () if layer_selected() else ((0, -10500, 1600), (-15500, -1500, 1600), (15500, -1500, 1600))


def point(values):
    x, z, y = values
    return ue.Vector(100 * x, 100 * y, 100 * z)


def install_layer_ship(world, map_name, force=False):
    if not force and not layer_selected():
        return None
    if map_name not in MAP_NAMES:
        raise ValueError("未识别的舰体关卡：" + map_name)
    source = DERIVED / "E04"
    with (source / "LayerSurveyHull.glb").open("rb") as stream:
        stream.seek(12)
        length, kind = struct.unpack("<II", stream.read(8))
        if kind != 0x4e4f534a:
            raise ValueError("缺少舰体资源表")
        gltf = json.loads(stream.read(length))
    parts = {n["name"]: REGISTRY.load_asset(BASE + n["name"]) for n in gltf["nodes"] if "mesh" in n}
    if not parts or not all(parts.values()):
        raise RuntimeError("请先完成层界资产导入与核验")
    data = json.loads((source / "LayerSurveyDocking.json").read_text(encoding="utf-8"))
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    existing = actors.get_all_level_actors()
    old = [a for a in existing if any(a.actor_has_tag(tag) for tag in ("E04_Moonship", "V7_HabitatLight", "Layer_HabitatLight"))]
    is_home = map_name == "E04_Mooring"
    if is_home:
        dock = data["dock"]
        face = point(dock["gltf_point_m"])
        outward = point(dock["gltf_outward"])
        desired = {"E04_DockFace": face, "E04_BridgeTip": face + outward / outward.length() * 300,
                   "E04_BridgeBase": point(dock.get("approach_start_gltf_m", [0, 7.8, -285]))}
        for tag, where in desired.items():
            match = [a for a in existing if a.actor_has_tag(tag)]
            if len(match) != 1 or (match[0].get_actor_location() - where).length() > 2:
                raise ValueError("实景站桥锚点与新舰物理端面不一致：" + tag)
    for actor in old:
        if not actors.destroy_actor(actor):
            raise RuntimeError("原有舰体实例未能移除")
    for name, part in parts.items():
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
        tags = ["E04_Moonship", name]
        if name in ("Layer_Upper", "Layer_Lower"):
            tags.append("Layer_Hull")
        if name == "Layer_Engines":
            tags.append("Layer_Drive")
        actor.set_editor_property("tags", tags)
        actor.set_actor_label(name)
        component = actor.static_mesh_component
        component.set_mobility(ue.ComponentMobility.MOVABLE)
        component.set_static_mesh(part)
        component.set_collision_profile_name("BlockAll" if is_home else "NoCollision")
    lights = data.get("habitat_lights_gltf_m", [])
    for idx, light in enumerate(lights):
        position = light.get("position", light.get("gltf_point_m")) if isinstance(light, dict) else light
        tint = light.get("color", [1.0, 0.76, 0.48]) if isinstance(light, dict) else [1.0, 0.76, 0.48]
        actor = actors.spawn_actor_from_class(ue.PointLight, point(position))
        actor.set_actor_label(f"LayerServiceLight_{idx + 1}")
        actor.set_editor_property("tags", ["Layer_HabitatLight"])
        lamp = actor.get_component_by_class(ue.PointLightComponent)
        lamp.set_mobility(ue.ComponentMobility.MOVABLE)
        lamp.set_editor_property("intensity_units", ue.LightUnits.UNITLESS)
        lamp.set_intensity(15.0)
        lamp.set_attenuation_radius(12000)
        lamp.set_light_color(ue.LinearColor(*tint, 1))
        lamp.set_cast_shadows(False)
    actual = [a for a in actors.get_all_level_actors() if a.actor_has_tag("E04_Moonship")]
    bound = {a.static_mesh_component.static_mesh.get_path_name() for a in actual}
    if len(actual) != len(parts) or bound != {m.get_path_name() for m in parts.values()}:
        raise RuntimeError("地图含旧舰残留或层界缺件：" + map_name)
    return {"ship": sorted(parts), "lights": len(lights), "dock": is_home}


def main():
    levels = ue.EditorLoadingAndSavingUtils
    report = {}
    for name in MAP_NAMES:
        path = "/Game/Voyage/Maps/" + name
        world = levels.load_map(path)
        report[name] = install_layer_ship(world, name, force=True)
        if not report[name] or not levels.save_map(world, path):
            raise RuntimeError("层界关卡无法保存：" + name)
    Path(os.environ["ARK_LAYER_MAP_REPORT"]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    ue.log("四张实景地图已改用层界勘察舰")


if __name__ == "__main__":
    main()
