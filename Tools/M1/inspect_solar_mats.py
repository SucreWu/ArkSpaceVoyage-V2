"""Inspect compression settings & materials of all Solar textures in UE."""
import unreal as ue

ar = ue.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous(["/Game/Voyage/Solar"], True)
for entry in sorted(ar.get_assets_by_path("/Game/Voyage/Solar", recursive=True), key=lambda e: str(e.package_name)):
    cls = str(entry.asset_class_path.asset_name)
    if cls == "Texture2D":
        t = entry.get_asset()
        ue.log(
            f"TEX {entry.package_name}: {t.blueprint_get_size_x()}x{t.blueprint_get_size_y()} "
            f"comp={t.get_editor_property('compression_settings')} srgb={t.get_editor_property('srgb')} "
            f"pf={t.get_editor_property('pixel_format') if hasattr(t, 'pixel_format') else 'n/a'}"
        )
    elif cls in ("Material", "MaterialInstanceConstant") and "S12" in str(entry.package_name):
        m = entry.get_asset()
        ue.log(f"MAT {entry.package_name} ({cls})")
        if cls == "MaterialInstanceConstant":
            for tp in m.texture_parameter_values:
                ue.log(f"  texParam {tp.parameter_info.name} = {tp.parameter_value.get_path_name() if tp.parameter_value else None}")
            for vp in m.vector_parameter_values:
                ue.log(f"  vecParam {vp.parameter_info.name} = {vp.parameter_value}")
            for sp in m.scalar_parameter_values:
                ue.log(f"  scaParam {sp.parameter_info.name} = {sp.parameter_value}")
