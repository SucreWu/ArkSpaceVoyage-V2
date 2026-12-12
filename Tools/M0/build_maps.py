"""在 UE 的 Python 命令行中从 M0 派生资产重新建立三张灰模关卡。"""

import runpy
import sys
from pathlib import Path

import unreal as ue


def set_camera_lens(camera, fov, exposure_bias=1.0):
    component = camera.get_component_by_class(ue.CameraComponent)
    component.set_field_of_view(fov)
    component.set_editor_property("constrain_aspect_ratio", False)
    settings = component.get_editor_property("post_process_settings")
    settings.set_editor_properties({
        "override_auto_exposure_method": True,
        "auto_exposure_method": ue.AutoExposureMethod.AEM_MANUAL,
        "override_auto_exposure_apply_physical_camera_exposure": True,
        "auto_exposure_apply_physical_camera_exposure": False,
        "override_auto_exposure_bias": True,
        "auto_exposure_bias": exposure_bias,
    })
    component.set_editor_property("post_process_settings", settings)


if __name__ == "__main__":
    tools_dir = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) / "Tools" / "M0"
    sys.path.insert(0, str(tools_dir))
    for filename in ("build_mooring.py", "build_survey.py"):
        runpy.run_path(str(tools_dir / filename))
