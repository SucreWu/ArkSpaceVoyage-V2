"""Inspect all S01-S16 actors inside /Game/Voyage/Maps/SolarSystem_Cruise."""
import json
from pathlib import Path

import unreal as ue

ue.EditorLoadingAndSavingUtils.load_map("/Game/Voyage/Maps/SolarSystem_Cruise")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()

anchors = {}
bodies = {}
for a in actors:
    tags = [str(t) for t in a.get_editor_property("tags")]
    label = a.get_actor_label()
    loc = a.get_actor_location()
    scale = a.get_actor_scale3d()
    for t in tags:
        if t.startswith("SolarAnchor_S"):
            anchors[t] = {
                "label": label,
                "loc_km": [round(loc.x / 100000.0, 2), round(loc.y / 100000.0, 2), round(loc.z / 100000.0, 2)],
                "tags": tags,
            }
        if t.startswith("SolarBody_S") or t.startswith("SolarAtmos_S") or t == "SolarEarthClouds":
            key = t.split("_")[-1] if "_" in t else "S04"
            comp = a.get_component_by_class(ue.StaticMeshComponent)
            mesh = comp.static_mesh if comp else None
            mat = comp.get_material(0) if comp else None
            origin, extent = a.get_actor_bounds(False)
            bodies.setdefault(key, []).append({
                "label": label,
                "mesh": mesh.get_path_name() if mesh else None,
                "mat": mat.get_path_name() if mat else None,
                "scale": [round(scale.x, 1), round(scale.y, 1), round(scale.z, 1)],
                "bounds_extent_km": [round(extent.x / 100000.0, 2), round(extent.y / 100000.0, 2), round(extent.z / 100000.0, 2)],
            })

report = {"total_actors": len(actors), "anchor_count": len(anchors), "anchors": dict(sorted(anchors.items())), "bodies": dict(sorted(bodies.items()))}
out = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / "M0Checks/solar_audit.json"
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
ue.log(f"太阳系核查结果已写入 {out}，共 {len(anchors)} 个锚点、{len(bodies)} 个天体")
