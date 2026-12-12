"""在独立 UE 工程内从 GLB 预检巡航舰体，按需安装，并保留安装前文件。"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from layer_fingerprints import compare


ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path("ArtSource/Derived/M0/E04")
PART_NAMES = ("Armor", "Corridor", "Dock06", "Gangways", "LoadHull", "Thermal", "Thrusters")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True, help="UE 安装根目录")
    parser.add_argument("--source", type=Path, required=True, help="导出的巡航舰体 GLB")
    parser.add_argument("--baseline", type=Path, help="V7 外形改版时指定原舰体的 StaticMeshes 父目录")
    parser.add_argument("--previous-import", type=Path, help="层界同路径更新时指定已安装版本的隔离导入目录")
    parser.add_argument("--stage", type=Path, required=True, help="新建独立隔离工程的位置")
    parser.add_argument("--install", action="store_true", help="验证全部通过后复制产物，记录安装前备份")
    args = parser.parse_args()
    stage = args.stage.resolve()
    if stage.exists():
        raise FileExistsError("请提供尚不存在的隔离目录：" + str(stage))
    layer = args.source.stem == "LayerSurveyHull"
    if not layer and (not args.baseline or not all((args.baseline / "StaticMeshes" / f"V7_{name}.uasset").is_file() for name in PART_NAMES)):
        raise ValueError("碰撞基线缺少原有七网格")
    group = "E04/LayerSurveyHull" if layer else "E04/V7_CruiseHull"
    content = Path("Content/Voyage") / group
    docking = args.source.with_name("LayerSurveyDocking.json" if layer else "V7_Docking.json")
    for item in (args.source, docking):
        if not item.is_file():
            raise FileNotFoundError(item)
    stage.mkdir(parents=True)
    project = stage / "MoonshipImport.uproject"
    project.write_text(json.dumps({"FileVersion": 3, "Plugins": [
        {"Name": name, "Enabled": True} for name in ("PythonScriptPlugin", "GeometryScripting")
    ]}, indent=2), encoding="utf-8")
    (stage / SOURCE).mkdir(parents=True)
    staged_source = stage / SOURCE / ("LayerSurveyHull.glb" if layer else "V7_CruiseHull.glb")
    shutil.copy2(args.source, staged_source)
    shutil.copy2(docking, stage / SOURCE / docking.name)
    if not layer:
        shutil.copytree(args.baseline / "StaticMeshes", stage / "Content/CollisionReference/StaticMeshes")
    report = stage / "hull.json"
    env = {**os.environ, "ARK_HULL_REPORT": str(report)}
    prior = None
    changed = None
    if args.previous_import:
        if not layer:
            raise ValueError("增量替换仅支持已在四张地图使用的层界")
        previous = args.previous_import.resolve()
        prior = json.loads((previous / "packages.json").read_text(encoding="utf-8"))
        prior_glb = previous / SOURCE / staged_source.name
        if digest(prior_glb) != prior["source_sha256"] or any(digest(ROOT / content / key) != value for key, value in prior["packages"].items()):
            raise ValueError("正式 UE 资产与指定的上一版导入记录不符")
        changes = compare(prior_glb, staged_source)
        (stage / "source-delta.json").write_text(json.dumps(changes, indent=2), encoding="utf-8")
        changed = {f"StaticMeshes/{name}.uasset" for name in changes["meshes"]["render"]}
        changed.update(f"Materials/{name}.uasset" for name in changes["materials"])
        changed.update(f"Textures/{name}.uasset" for name in changes["textures"])
        dock_before = json.loads((previous / SOURCE / docking.name).read_text(encoding="utf-8"))["dock"]
        same_dock = dock_before == json.loads(docking.read_text(encoding="utf-8"))["dock"]
        for key in prior["packages"]:
            item = Path(key)
            if item.parts[0] == "StaticMeshes" and same_dock and item.stem not in changes["meshes"]["geometry"]:
                ref = stage / "Content/CollisionReference" / item
                ref.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / content / item, ref)
        if not same_dock:
            raise ValueError("新舰泊位定义改变，不能沿用现有地图直接安装")
    script_name = "import_layer_hull.py" if layer else "import_moonship_hull.py"
    cmd = [str(args.engine / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"), str(project),
           "-run=pythonscript", f"-script={Path(__file__).with_name(script_name)}",
           "-unattended", "-NullRHI", "-NoSound", "-NoSplash", "-NoLiveCoding",
           f"-abslog={stage / 'import.log'}"]
    with (stage / "console.log").open("wb") as log:
        subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    checks = json.loads(report.read_text(encoding="utf-8"))
    assets = [Path("StaticMeshes") / (name + ".uasset") for name in checks["meshes"]]
    assets += [Path("Materials") / (name + ".uasset") for name in checks["materials"]]
    assets += [Path("Textures") / (name + ".uasset") for name in checks.get("textures", {})]
    files = {asset.as_posix(): digest(stage / content / asset) for asset in assets}
    if prior is not None:
        if set(files) != set(prior["packages"]):
            raise ValueError("新旧 UE 包集合不同，不能使用同路径增量更新")
        for key in files.keys() - changed:
            files[key] = prior["packages"][key]
    input_hash = digest(staged_source)
    if args.install:
        if digest(args.source) != input_hash or digest(docking) != digest(stage / SOURCE / docking.name):
            raise ValueError("隔离构建期间舰体源或对接坐标已更新，请以新源重建")
        backup = stage / "before-install"
        if prior and any(digest(ROOT / content / key) != value for key, value in prior["packages"].items()):
            raise ValueError("隔离导入期间正式舰体已改变，请从当前资产重新计算差异")
        assets = [asset for asset in assets if changed is None or asset.as_posix() in changed]
        originals = [asset for asset in assets if (ROOT / content / asset).is_file()]
        for asset in originals:
            (backup / asset).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / content / asset, backup / asset)
        done = []
        try:
            for asset in assets:
                dest = ROOT / content / asset
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=dest.parent, suffix=".pending", delete=False) as stream:
                    temporary = Path(stream.name)
                try:
                    shutil.copy2(stage / content / asset, temporary)
                    if digest(temporary) != files[asset.as_posix()]:
                        raise OSError("资产复制校验失败：" + str(asset))
                    os.replace(temporary, dest)
                    done.append(asset)
                finally:
                    temporary.unlink(missing_ok=True)
        except BaseException:
            for asset in reversed(done):
                if asset in originals:
                    shutil.copy2(backup / asset, ROOT / content / asset)
                else:
                    (ROOT / content / asset).unlink()
            raise
    report_data = {"source_sha256": input_hash, "asset_group": group,
                   "installed": args.install, "packages": files}
    if changed is not None:
        report_data["refreshed_packages"] = sorted(changed)
    (stage / "packages.json").write_text(json.dumps(report_data, indent=2), encoding="utf-8")
    print(f"已验证 {len(checks['meshes'])} 个网格与 {len(checks['materials'])} 个材质，记录位于 {stage}")


if __name__ == "__main__":
    main()
