"""核对原包与本次 APK 的启动参数、旧街代码标志、签名和输入快照。只读，不连接设备。"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "ArtSource/Derived/Interior/SuspendedCity/v014_7B/ArkSpaceVoyage_D07_v014_7B.apk"
PACKAGE = "com.arkspacevoyage.v2"
VERSION = "1.0.16"
OLD = ("ark.Interior.UseSuspendedCity", "晨昏街", "BuildHabitat", "ArkHabitat.cpp")
NEW = ("进舰落点", "左侧个人舱", "直走回广场", "返回悬海城", "开启隔离门", "前往合星井", "前往生态区")
CMD = '-project="../../../ArkSpaceVoyage/ArkSpaceVoyage.uproject"'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def probe(path):
    with ZipFile(path) as archive:
        cmd = archive.read("assets/UECommandLine.txt").decode("utf-8-sig").strip()
        require(cmd == CMD, "启动参数含额外内容，请重新核对普通图标路径")
        blob = archive.read("lib/arm64-v8a/libUnreal.so")
        def present(word):
            return any(word.encode(fmt) in blob for fmt in ("utf-16-le", "utf-8", "utf-32-le"))
        return {"启动参数": cmd, "旧标志": [s for s in OLD if present(s)],
                "现有入口": [s for s in NEW if present(s)]}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_signs(game, check):
    folder = "Content/Voyage/Interior/SuspendedCity/Signs"
    name = "T_CityWayfinding"
    relative = Path(folder) / (name+".uasset")
    require(digest(ROOT/relative) == digest(game/relative), "构建副本中门牌图集版本不同")
    with (check/"单包清单.csv").open(encoding="utf-8-sig", newline="") as f:
        labels = [row for row in csv.DictReader(f, skipinitialspace=True)
                  if "/"+folder+"/"+name+"." in row["Filename"]]
    require({Path(r["Filename"]).suffix for r in labels} == {".uasset", ".ubulk"}, "未找到门牌或纹理数据块")
    # 前序 inspect_package 已校验两个容器与 APK 一致，在同一份容器中仅解出本张图。
    directory = game/"Saved/StagedBuilds/Android_ASTC/ArkSpaceVoyage/Content/Paks"
    utoc = directory/"ArkSpaceVoyage-Android_ASTC.utoc"
    pack = Path(os.environ["UE_ROOT"])/"Engine/Binaries/Win64/UnrealPak.exe"
    target = check/"门牌回读"
    target.mkdir(exist_ok=True)
    require(utoc.is_file(), "未找到安卓资源容器")
    with (check/"门牌回读.log").open("wb") as stream:
        subprocess.run([pack,utoc,"-Extract",target,"-Filter=*T_CityWayfinding*","-unattended"],
                       stdout=stream,stderr=subprocess.STDOUT,timeout=420,check=True)
    [payload] = list(target.rglob(name+".uexp"))
    formats = set(re.findall(rb"PF_[A-Za-z0-9_]{3,34}\x00",payload.read_bytes()))
    require(formats == {b"PF_ASTC_6x6\x00"}, "门牌贴图格式未通过")
    return {"图集": name, "格式": "ASTC 6×6", "包内压缩字节":sum(int(r["CompressedSize"]) for r in labels),
            "输入摘要":digest(game/relative)}


def inspect(build):
    check = build / "Check"
    data = read(build / "构建.json")
    verified = read(check / "样板校验.json")
    apk = Path(data["安装包"]).resolve()
    require(apk.is_relative_to((build / "Archive").resolve()), "未找到本批次归档")
    require(data["退出码"] == 0 and data["SHA256"].lower() == verified["摘要"].lower() == digest(apk),
            "归档或校验记录与包体不同")
    new, old = verified["新包签名"], verified["基线签名"]
    require(new["包名"] == old["包名"] == PACKAGE and new["版本名"] == VERSION, "包名或版本不符")
    require(new["证书"] == old["证书"] and new["版本号"] >= old["版本号"], "同签名更新条件不足")
    with (check / "输入快照.csv").open(encoding="utf-8-sig", newline="") as f:
        files = {Path(row["文件"]): row["SHA256"].lower() for row in csv.DictReader(f)}
    folders = ("Config", "Source", "Content/Voyage/Interior/Hydroponics")
    for root in (ROOT, Path(data["工程"]).parent):
        current = {file.relative_to(root): digest(file) for folder in folders
                   for file in (root / folder).rglob("*") if file.is_file()}
        require(files == current, "源码、配置或水培资源与构建输入不一致")
        require(not (root / "Source/ArkSpaceVoyage/Private/ArkHabitat.cpp").exists(), "旧住宅生成代码仍在")
    signage = verify_signs(Path(data["工程"]).parent, check)
    before = probe(BASE)
    after = probe(apk)
    require(all(label in before["旧标志"] for label in OLD[:2]), "缺少旧包对照特征")
    require(not after["旧标志"], "原生库仍包含旧街入口或生成代码")
    require(after["现有入口"] == list(NEW), "未读到全部新场景入口")
    report = {"基线": before, "新包": after, "门牌": signage, "输入文件数": len(files), "包名": PACKAGE, "版本": VERSION,
              "同签名": True, "字节数": apk.stat().st_size, "SHA256": verified["摘要"].lower()}
    (check / "入口核验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("归档核验通过，旧街入口已移除，原包签名与现有入口匹配", report["SHA256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="构建批次目录")
    inspect(parser.parse_args().build)
