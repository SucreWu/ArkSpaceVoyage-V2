"""核对实际交付 APK 内的舱室资产、贴图依赖、包名、版本、签名和工程输入，禁止只按烹饪目录判断。"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "M0"))
import verify_android_package as cooked

APP = "com.arkspacevoyage.v2"
VERSION = "1.0.20"
FOLDER = "Voyage/Interior/CabinRooms"
KIT = "/Game/" + FOLDER + "/"


def need(valid, reason):
    if not valid:
        raise RuntimeError(reason)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def run(*cmd):
    cmdline = [str(x) for x in cmd]
    cmdlog = subprocess.run(cmdline, timeout=420, capture_output=True)
    need(cmdlog.returncode == 0, "核对安卓包失败 " + Path(cmdline[0]).name + " " + cmdlog.stderr.decode("utf8", "replace")[-210:])
    return cmdlog.stdout.decode("utf8", "replace").strip()


def certificate(apk):
    signer = Path(os.environ["ROOM_ANDROID"]) / "lib/apksigner.jar"
    java = Path(os.environ["JAVA_HOME"]) / "bin/java.exe"
    result = run(java, "-jar", signer, "verify", "--print-certs", apk)
    values = re.findall(r"(?m)^Signer #\d+ certificate SHA-256 digest:\s*([A-Fa-f0-9]{64})", result)
    need(len(values) == 1, "签名数量或证书摘要异常")
    return values[0].lower()


def read_manifest(apk):
    text = run(Path(os.environ["ROOM_ANDROID"]) / "aapt.exe", "dump", "badging", apk)
    m = re.search(r"package: name='([^']*)' versionCode='(\d+)' versionName='([^']*)'", text)
    need(m and m[1] == APP, "安卓应用包名异常")
    return {"包名": m[1], "版本码": m[2], "版本": m[3], "签名": certificate(apk)}


def verify_input(build):
    project = Path(read(build / "构建.json")["工程"]).resolve()
    need(project.is_relative_to(build.resolve().parent) and project.name=="ArkSpaceVoyage.uproject", "需使用独立构建目录")
    game = project.parent
    active = []
    for part in ("Config", "Source", "Content/" + FOLDER, "Content/Voyage/Interior/Hydroponics",
                 "Content/Voyage/Interior/SuspendedCity/Signs", "Content/Voyage/Interior/SuspendedCity/Plan",
                 "Content/Voyage/Interior/SuspendedCity/Crew", "Content/Voyage/Interior/M_Deck.uasset",
                 "Content/Voyage/Interior/M_CabinPhoto.uasset"):
        from_path = ROOT / part
        inputs = [from_path] if from_path.is_file() else [path for path in sorted(from_path.rglob("*")) if path.is_file()]
        need(inputs, "构建输入不存在 " + part)
        for path in inputs:
            rel = path.relative_to(ROOT)
            value = digest(path)
            need(digest(game / rel) == value, "开发工程与构建输入不同 " + rel.as_posix())
            active.append({"路径": rel.as_posix(), "摘要": value, "字节": path.stat().st_size})
    write(build / "Check/新舱输入.json", active)
    return len(active)


def verify_entry(apk, report):
    with ZipFile(apk) as archive:
        flag = archive.read("assets/UECommandLine.txt").decode("utf-8-sig").strip()
        need(flag == '-project="../../../ArkSpaceVoyage/ArkSpaceVoyage.uproject"', "必须从默认游戏入口启动")
        binary = archive.read("lib/arm64-v8a/libUnreal.so")
        def contains(s):
            return any(s.encode(mode) in binary for mode in ("utf-16-le","utf8","utf-32-le"))
        visible = ("舱室导航", "机甲实验室", "医疗室", "健身房", "作战指挥室", "开启隔离门", "穿门回城", "返回悬海城", "前方客梯回悬海城",
                   "悬海观测室", "前往机甲实验室", "检视机甲", "退出检视", "放大细节", "查看全身",
                   "按钮大小", "ArkVoyage.HUD", "ButtonPercent")
        for label in visible:
            need(contains(label), "原生库未找到入口 " + label)
        removed = ("ark.Interior.UseSuspendedCity", "晨昏街", "BuildHabitat", "ArkHabitat.cpp", "飞行研究室",
                   "合星井", "巡天工场", "工场联络梯", "镜阵合焦", "ArkAtrium.cpp", "ArkWorkshop.cpp", "ark.HudProbe", "ark.CabinLab", "ark.CheckCityCrew")
        for label in removed:
            need(not contains(label), "仍有旧场景入口 " + label)
        report["原生库SHA256"] = hashlib.sha256(binary).hexdigest()
        report["入口"] = visible
        report["已排除"] = removed
        report["命令行"] = flag


def verify_texture(exe, path):
    folder = path / "纹理回读"
    folder.mkdir(exist_ok=True)
    utoc = path / (cooked.ANDROID_CONTAINER + ".utoc")
    run(exe, utoc, "-Extract", folder, "-Filter=*T_CR_*", "-unattended")
    files = sorted(folder.rglob("T_CR_*.uexp"))
    need(len(files) == 9 and all(f.stem != "T_CR_Light" for f in files), "九张舱内贴图不符或残留投光纹理")
    table = {}
    for file in files:
        formats = set(re.findall(rb"PF_[A-Za-z0-9_]{3,34}\x00", file.read_bytes()))
        need(len(formats) == 1, "安卓纹理格式字段不完整 " + file.stem)
        table[file.stem] = next(iter(formats))[:-1].decode("ascii")
        need(table[file.stem].startswith("PF_ASTC_"), "安卓贴图压缩异常 " + file.stem)
    return table


def compare_resources(first, second):
    """重打包时允许暂存标记文件的 ZIP 时间变化，资源及其余归档字节必须一致。"""
    import struct

    target = "Engine/Config/StagedBuild_ArkSpaceVoyage.ini"
    block = 4 * 1024 * 1024
    with ZipFile(first) as a, ZipFile(second) as b:
        need(a.namelist() == b.namelist() and a.namelist().count(target) == 1, "资源清单变动")
        index = a.namelist().index(target)
        old = a.getinfo(target)
        new = b.getinfo(target)
        need(old.header_offset == new.header_offset and a.start_dir == b.start_dir, "归档字段位置变化")
        second.seek(b.start_dir)
        for n in range(index + 1):
            location = second.tell()
            header = second.read(46)
            need(header[:4] == b"PK\x01\x02", "缺少归档目录头")
            length, extra, note = struct.unpack_from("<HHH", header, 28)
            name = second.read(length)
            second.seek(extra + note, 1)
        need(name == target.encode("ascii"), "未定位到归档标记文件")
        allowed = {start + i for start in (new.header_offset + 10, location + 12) for i in range(4)}
        stamps = [str(v.date_time) for v in (old, new)]
    first.seek(0)
    second.seek(0)
    seen = set()
    offset = 0
    sums = [hashlib.sha256(), hashlib.sha256()]
    while True:
        x = first.read(block)
        y = second.read(block)
        need(len(x) == len(y), "容器长度不一致")
        if not x:
            break
        sums[0].update(x)
        sums[1].update(y)
        if x != y:
            for k, (v, w) in enumerate(zip(x, y)):
                if v != w:
                    pos = offset + k
                    need(pos in allowed, "重新封装时资源内容有变化，字节位置 " + str(pos))
                    seen.add(pos)
        offset += len(x)
    need(offset > 1_000_000, "资源容器不完整")
    return {"时间字段": target, "时间": stamps, "时间字节差异位置": sorted(seen), "字节": offset,
            "之前": sums[0].hexdigest(), "本次": sums[1].hexdigest()}


def verify_crew(exe, path, archive, rows):
    """回读安装包内的场景引用、双人网格和动作来源，不依赖编辑器目录推断安卓内容。"""
    sys.path.insert(0, str(ROOT / "Tools/Interior/CityCrew"))
    from update_plan import check_plan
    proof = check_plan(ROOT)
    prefix = "/Voyage/Interior/SuspendedCity/"
    crew = [row for row in rows if prefix + "Crew/" in row["Filename"]]
    need(not any(prefix + "People/" in row["Filename"] for row in rows), "安装包仍包含旧版早餐亭动画")
    expect = {kind + who + ".uasset" for who in proof["动画源"] for kind in ("Rig_", "SK_")}
    names = {Path(r["Filename"]).name for r in crew if r["ChunkType"] == "ExportBundleData"}
    need(names == expect, "早餐亭原包缺件 " + str(names ^ expect))
    need(not any(r["ChunkType"] == "MemoryMappedBulkData" for r in crew), "双人角色仍有映射块")
    folder = path / "角色回读"
    folder.mkdir(exist_ok=True)
    pak = folder / (cooked.ANDROID_CONTAINER + ".pak")
    with ZipFile(archive) as obb:
        cooked.copy_member(obb, "ArkSpaceVoyage/Content/Paks/" + pak.name, pak)
    run(exe, pak, "-Extract", folder, "-Filter=*Scene.json", "-unattended")
    staged = [f for f in folder.rglob("Scene.json") if f.as_posix().endswith(prefix+"Plan/Scene.json")]
    need(len(staged) == 1 and digest(staged[0]) == proof["场景摘要"], "安卓包内的场景清单与工程不同")
    utoc = path / (cooked.ANDROID_CONTAINER + ".utoc")
    run(exe, utoc, "-Extract", folder, "-Filter=*/SuspendedCity/Crew/*", "-unattended")
    for who, sha in proof["动画源"].items():
        parts = list(folder.rglob("SK_" + who + ".uexp"))
        need(len(parts) == 1, "未回读到角色网格 " + who)
        raw = parts[0].read_bytes()
        need(sha.encode() in raw or sha.encode("utf-16-le") in raw, "成品内动作来源摘要不同 " + who)
    proof.update({"包内角色":sorted(names), "角色容器压缩字节":sum(int(r["CompressedSize"]) for r in crew),
                  "双人映射块":0, "旧目录项":0})
    return proof


def verify_content(path, apk, report):
    exe = Path(os.environ["UE_ROOT"]) / "Engine/Binaries/Win64/UnrealPak.exe"
    archive = path / "main.obb"
    if not archive.exists():
        with ZipFile(apk) as outer:
            need(outer.getinfo("assets/main.obb.png").file_size > 1000000, "扩展资源缺失")
            need(outer.getinfo("lib/arm64-v8a/libUnreal.so").file_size > 1000000, "安卓原生库缺失")
            cooked.copy_member(outer, "assets/main.obb.png", archive)
    if "资源摘要" in report:
        need(digest(archive) == report["资源摘要"], "交付 APK 的资源容器不符")
    if not (path / "packages.csv").exists():
        with ZipFile(archive) as obb:
            rows = cooked.list_cooked_packages(exe, obb, path)
    else:
        with (path / "packages.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream, skipinitialspace=True))
    report["早餐亭"] = verify_crew(exe, path, archive, rows)
    assets = sorted((ROOT / "Content" / FOLDER).glob("*.uasset"))
    want = {file.name for file in assets}
    live = [row for row in rows if ("/Content/"+FOLDER+"/") in row["Filename"]]
    got = {Path(row["Filename"]).name for row in live if row["ChunkType"] == "ExportBundleData"}
    need(want == got, "缺少模型或遗留多余资产 " + str(got ^ want))
    for key, count in (("SM_CR_", 24), ("M_CR_", 6), ("T_CR_", 9)):
        need(sum(name.startswith(key) for name in got) == count, "成品内资产数量不符 " + key)
    need(any(row["Filename"].endswith("/SuspendedCity/Signs/T_CityWayfinding.uasset") for row in rows), "缺少客梯标识")
    for crop in ("Sprout", "Leaf", "Heart"):
        need(any(row["Filename"].endswith("/Hydroponics/SM_Hydro"+crop+".uasset") for row in rows), "缺少水培苗 " + crop)
    shaders = sorted({Path(row["Filename"]).name for row in rows if "ShaderArchive-ArkSpaceVoyage-" in row["Filename"]})
    need(any("VULKAN" in shader.upper() for shader in shaders) and any("GLSL" in shader.upper() for shader in shaders), "安卓着色器库不全")
    report["贴图格式"] = verify_texture(exe, path)
    details = cooked.describe(exe, path, KIT+"*", "舱室引用.txt")
    need("T_CR_Light" not in details, "舱室材质仍引用投光纹理")
    report["已移除窗光投射"] = True
    spec = read(Path(os.environ["ROOM_ART"]) / "装配.json")
    links = {}
    for key, value in spec["网格"].items():
        name = "SM_CR_" + key
        section = cooked.package_section(details, KIT + name)
        mat = "M_CR_" + value["材质"]
        need(KIT + mat + "." in section, name + " 缺少材质 " + mat)
        links[name] = mat
    for key, textures in {"Sea": ["Sea"], "Planet": ["Planet"], "Pot": ["PotBase", "PotNormal", "PotORM"],
                          "Armor": ["Base", "Normal", "ORM"], "Bay": ["Sea", "Planet"],
                          "Finish": ["Base", "Normal", "ORM", "Signal"]}.items():
        mat = "M_CR_" + key
        section = cooked.package_section(details, KIT + mat)
        for tex in textures:
            need(KIT + "T_CR_" + tex + "." in section, mat+" 缺少贴图 "+tex)
        links[mat] = ["T_CR_" + tex for tex in textures]
    report.update({"网格": len(spec["网格"]), "材质": 6, "贴图": 9, "引用": links, "着色器": shaders,
                   "资产": sorted(got), "舱室容器压缩字节": sum(int(r["CompressedSize"]) for r in live)})
    print("交付包装配引用已核对", len(got), "项", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="原游戏完整构建批次")
    parser.add_argument("previous", type=Path, help="已验证的上一版完整构建批次")
    args = parser.parse_args()
    src, prev = [read(base/"构建.json") for base in (args.build, args.previous)]
    apk, old = [Path(item["安装包"]) for item in (src, prev)]
    sig = digest(apk)
    need(sig == src["SHA256"].lower() and src["退出码"] == 0 and sig != prev["SHA256"].lower(), "本次构建记录不一致")
    need(digest(old) == prev["SHA256"].lower(), "上一版构建记录不一致")
    report = read_manifest(apk)
    last = read_manifest(old)
    need(report["版本"] == VERSION and last["版本"] == "1.0.19", "版本序列不符")
    need(report["签名"] == last["签名"] and int(report["版本码"]) >= int(last["版本码"]), "签名改变或版本回退")
    need(apk.stat().st_size <= min(950 * 1024**2, src["包体预算"]), "包体超出红线")
    out = args.build / "Check"
    report.update({"SHA256": sig, "字节": apk.stat().st_size, "上一版字节": old.stat().st_size,
                   "上一版SHA256": prev["SHA256"].lower(), "输入文件数": verify_input(args.build)})
    print("通过包名、版本、签名及构建输入核对", report["版本"], flush=True)
    path = out / ("Cabin_" + sig[:12])
    path.mkdir(exist_ok=True)
    verify_entry(apk, report)
    if "复用构建" in src:
        cache = args.build.parent / src["复用构建"]
        checkpoint = read(cache / "构建.json")
        original = Path(checkpoint["安装包"])
        with ZipFile(original) as oldzip:
            previous_native = hashlib.sha256(oldzip.read("lib/arm64-v8a/libUnreal.so")).hexdigest()
            need(previous_native != report["原生库SHA256"], "修正前后原生程序没有发生变化")
            with ZipFile(apk) as newzip, oldzip.open("assets/main.obb.png") as before, newzip.open("assets/main.obb.png") as after:
                proof = compare_resources(before, after)
            need(proof["本次"] == src["资源摘要"].lower(), "交付包与本次封装结果不匹配")
            report["封装复核"] = proof
            report["资源摘要"] = proof["本次"]
        need("ArkCameraPawnInterior.cpp" in src["更新源码"], "原生更新范围不符")
        report["原生更新"] = src["更新源码"]
    verify_content(path, apk, report)
    report["通过"] = True
    write(out / "入口核验.json", report)
    print("成品回读通过", round(report["字节"] / 1024**2, 2), "MiB", flush=True)


if __name__ == "__main__":
    main()
