"""已导入层界资产后，备份并切换四张地图；失败时还原这四张原地图。"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from stage_moonship_hull import ROOT, digest


MAPS = ("E04_Mooring", "SolarSystem_Cruise", "Galactic_Cruise", "Extragalactic_Cruise")


def activate(engine, record):
    record.mkdir(parents=True, exist_ok=False)
    files = [ROOT / "Content/Voyage/Maps" / (name + ".umap") for name in MAPS]
    for path in files:
        shutil.copy2(path, record / path.name)
    old = {p.name: digest(p) for p in files}
    (record / "before.json").write_text(json.dumps(old, indent=2), encoding="utf-8")
    selection = ROOT / "ArtSource/Derived/M0/E04/ActiveMoonship.json"
    if selection.is_file():
        shutil.copy2(selection, record / selection.name)
    output = record / "maps.json"
    env = {**os.environ, "ARK_LAYER_MAP_REPORT": str(output)}
    cmd = [str(engine / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"), str(ROOT / "ArkSpaceVoyage.uproject"),
           "-run=pythonscript", f"-script={Path(__file__).with_name('layer_ship_maps.py')}",
           "-NullRHI", "-unattended", "-NoSound", "-NoSplash", "-NoLiveCoding",
           f"-abslog={record / 'map-editor.log'}"]
    try:
        with (record / "console.log").open("wb") as log:
            subprocess.run(cmd, env=env, stdout=log, stderr=log, check=True)
        report = json.loads(output.read_text(encoding="utf-8"))
        for name, path in zip(MAPS, files):
            payload = path.read_bytes()
            for part in report[name]["ship"]:
                ref = ("/Game/Voyage/E04/LayerSurveyHull/StaticMeshes/" + part).encode()
                if ref not in payload:
                    raise ValueError(f"{name} 未保存真实模型引用 {part}")
            if b"/Game/Voyage/E04/V7_CruiseHull/StaticMeshes/" in payload:
                raise ValueError(name + " 仍含弯月原型资产引用")
        choice = selection.with_suffix(".pending")
        choice.write_text(json.dumps({"model": "LayerSurveyHull"}, indent=2) + "\n", encoding="utf-8")
        (record / "after.json").write_text(json.dumps({p.name: digest(p) for p in files}, indent=2), encoding="utf-8")
        os.replace(choice, selection)
    except BaseException:
        for path in files:
            shutil.copy2(record / path.name, path)
        raise
    print("已将层界设为母港与三张巡航图默认舰型，记录位于 " + str(record))


def restore(record):
    old = json.loads((record / "before.json").read_text(encoding="utf-8"))
    current = json.loads((record / "after.json").read_text(encoding="utf-8"))
    if set(old) != {name + ".umap" for name in MAPS} or old.keys() != current.keys():
        raise ValueError("四张地图的切换记录不齐")
    for name in old:
        if digest(record / name) != old[name] or digest(ROOT / "Content/Voyage/Maps" / name) != current[name]:
            raise ValueError("地图在切换后已被修改，或初始快照校验失败：" + name)
    selection = ROOT / "ArtSource/Derived/M0/E04/ActiveMoonship.json"
    if json.loads(selection.read_text(encoding="utf-8"))["model"] != "LayerSurveyHull":
        raise ValueError("当前主舰选择已经改变")
    files = ROOT / "Content/Voyage/Maps"
    # 先准备同卷文件，再原子替换；任一替换失败时可安全返回层界。
    with tempfile.TemporaryDirectory(dir=files) as temp:
        scratch = Path(temp)
        for name in old:
            shutil.copy2(record / name, scratch / name)
            shutil.copy2(files / name, scratch / (name + ".current"))
        if (record / selection.name).is_file():
            shutil.copy2(record / selection.name, scratch / selection.name)
        else:
            (scratch / selection.name).write_text('{\n  "model": "V7_CruiseHull"\n}\n', encoding="utf-8")
        done = []
        try:
            for name in old:
                os.replace(scratch / name, files / name)
                done.append(name)
            os.replace(scratch / selection.name, selection)
        except BaseException:
            for name in reversed(done):
                os.replace(scratch / (name + ".current"), files / name)
            raise
    print("已从切换前快照恢复四张地图与原主舰选择")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, help="UE 安装根目录")
    parser.add_argument("--restore", action="store_true", help="实际恢复指定切换记录中的原型和地图")
    parser.add_argument("--record", required=True, type=Path, help="未使用的新回滚与验收记录目录")
    args = parser.parse_args()
    if args.restore:
        restore(args.record.resolve())
    elif args.engine:
        activate(args.engine, args.record.resolve())
    else:
        parser.error("切换到层界请传入 --engine，恢复原型请使用 --restore")
