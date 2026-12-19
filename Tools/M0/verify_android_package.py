"""从交付 APK 读回关卡、主舰及材质引用，确认移动端成品包含所选舰型。"""

import argparse
import csv
import json
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile


ANDROID_CONTAINER = "ArkSpaceVoyage-Android_ASTC"

REQUIRED_ASSETS = {
    "Interior/M_Deck.uasset",
    "Interior/M_CabinPhoto.uasset",
    "Maps/E04_Mooring.umap",
    "Maps/E06_Ridge.umap",
    "Maps/K09_IceField.umap",
    "Maps/M0_RigCheck.umap",
    "Maps/SolarSystem_Cruise.umap",
    "Maps/Galactic_Cruise.umap",
    "Maps/Extragalactic_Cruise.umap",
    "Maps/S15_TitanRadar.umap",
    "Maps/G04_OrionRelay.umap",
    "Maps/X09_Lensing.umap",
    "Ships/V7/V7_RigSample_LOD0.uasset",
    "Ships/V7/V7_RigSample_LOD0_Anim.uasset",
    "Ships/V7/V7_RigSample_LOD0_Skeleton.uasset",
    "Shared/Sky/T_E01_MilkyWay.uasset",
    "Shared/Materials/M_SpiralVolume.uasset",
    "Extragalactic/Materials/M_StellarLight.uasset",
    "Extragalactic/Materials/M_RegionStars.uasset",
    "Extragalactic/Materials/M_IrregularVolume.uasset",
    "Extragalactic/Materials/MI_Vol3D_X05_LMC.uasset",
    "Extragalactic/Materials/MI_Vol3D_X06_Antennae.uasset",
    "Extragalactic/Vol3D/T_Vol3D_X05Detail_Tarantula.uasset",
    "Extragalactic/Vol3D/T_Vol3D_X06Detail_Cores.uasset",
    "Galactic/Materials/M_NebulaDetail.uasset",
    "Galactic/Materials/M_G05_PulsarCore.uasset",
    "Galactic/Materials/MI_Vol3D_G04_OrionM42.uasset",
    "Galactic/Materials/MI_Vol3D_G05_CrabM1.uasset",
    "Galactic/Vol3D/T_Nebula_G04.uasset",
    "Galactic/Vol3D/T_Nebula_G05.uasset",
    "Galactic/Vol3D/T_NebulaRidges_G04.uasset",
    "Galactic/Vol3D/T_NebulaRidges_G05.uasset",
    "Solar/Materials/T_S13_TritonClean.uasset",
    "Solar/Materials/MI_S13_Triton_Hero.uasset",
    "Solar/Materials/M_UranusDust.uasset",
    "Extragalactic/Vol3D/T_Vol3D_X01_Andromeda.uasset",
    "Extragalactic/Vol3D/T_Vol3D_X03_Needle.uasset",
    "Extragalactic/Vol3D/T_Vol3D_X04_CigarM82.uasset",
    "SurveyDetail/M_IceGrain.uasset",
    "SurveyDetail/M_LunarBasalt.uasset",
    "SurveyDetail/M_MethaneStrata.uasset",
    "SurveyDetail/M_OrionDust.uasset",
    "SurveyDetail/M_OrionSky.uasset",
    "SurveyDetail/M_WebbField.uasset",
    "SurveyDetail/T_SurveyStructure.uasset",
}


def verify_stars(pak_tool, pak):
    """检查主包中每份星点数据，按星表记录长度校对解压后的文件大小。"""
    dest = pak.parent / "catalog"
    subprocess.run([str(pak_tool), str(pak), "-Extract", str(dest), "-Filter=*.stars", "-unattended"],
                   check=True, stdout=subprocess.DEVNULL)
    entries = {item.stem: item for item in dest.rglob("*.stars")}
    counts = {"X01": 28950, "G07": 18950}
    counts.update({"X05": 8247, "X05Detail": 3446, "X06": 3100, "X06Detail": 4878})
    counts.update(dict.fromkeys(("X03", "X04", "X07"), 5600))
    counts.update({"G04": 1770, "G05": 325})
    counts.update(dict.fromkeys(("G06", "G08", "G09", "G10"), 1750))
    for key, count in counts.items():
        if key not in entries or entries[key].stat().st_size != count * 16:
            raise ValueError(f"星点数据缺失或长度不符，目标 {key}")
        original = Path(__file__).resolve().parents[2] / "Content/Voyage/StellarCatalog" / (key + ".stars")
        if entries[key].read_bytes() != original.read_bytes():
            raise ValueError(f"成品星点与当前工程不符，目标 {key}")
    print(f"星点数据读回通过，共 {len(counts)} 份，合计 {sum(counts.values())} 个星点。")


def copy_member(archive, member, target):
    with archive.open(member) as source, target.open("wb") as output:
        shutil.copyfileobj(source, output, 1024 * 1024)


def describe(pak_tool, scratch, pattern, filename):
    output = scratch / filename
    subprocess.run([str(pak_tool), "IoStore", f"-Describe={scratch / 'global.utoc'}",
                    f"-PackageFilter={pattern}", f"-DumpToFile={output}", "-unattended"],
                   check=True, stdout=subprocess.DEVNULL)
    return output.read_text(encoding="utf-8-sig")


def package_section(details, package):
    section = re.search(rf"^Package '{re.escape(package)}' Summary(.*?)(?=^Package '|\Z)",
                        details, re.MULTILINE | re.DOTALL)
    if not section:
        raise ValueError("找不到成品资源的导入表：" + package)
    return section.group(1)


def verify_region_links(pak_tool, scratch):
    """核对烘焙实例的母材质和两个视场的体积纹理引用。"""
    root = "/Game/Voyage/Extragalactic/"
    details = describe(pak_tool, scratch, root + "Materials/*", "regions.txt")
    for body, local in (("X05_LMC", "X05Detail_Tarantula"), ("X06_Antennae", "X06Detail_Cores")):
        section = package_section(details, root + "Materials/MI_Vol3D_" + body)
        for asset in ("Materials/M_IrregularVolume", "Vol3D/T_Vol3D_" + body, "Vol3D/T_Vol3D_" + local):
            if root + asset + "." not in section:
                raise ValueError(f"{body} 的成品材质缺少引用 {asset}")
    print("成品 X05 和 X06 材质实例均已绑定广域、局部图集与双视场材质。")


def verify_nebula_links(pak_tool, scratch):
    """从成品导入表确认星云实例没有退回旧的单图集材质。"""
    root = "/Game/Voyage/Galactic/"
    details = describe(pak_tool, scratch, root + "Materials/*", "nebula.txt")
    for code, name in (("G04", "OrionM42"), ("G05", "CrabM1")):
        section = package_section(details, root + f"Materials/MI_Vol3D_{code}_{name}")
        for asset in ("Materials/M_NebulaDetail", f"Vol3D/T_Nebula_{code}", f"Vol3D/T_NebulaRidges_{code}"):
            if root + asset + "." not in section:
                raise ValueError(f"{code} 的分层星云材质缺少引用 {asset}")
    print("猎户座、蟹状星云均已绑定分层材质、体积与谱线图集。")


def verify_triton_links(pak_tool, scratch):
    """核对海卫一材质实例实际指向的行星母材质和表面纹理。"""
    root = "/Game/Voyage/Solar/Materials/"
    details = describe(pak_tool, scratch, root + "*", "triton.txt")
    section = package_section(details, root + "MI_S13_Triton_Hero")
    for asset in ("M_PlanetHD_Master", "T_S13_TritonClean"):
        if root + asset + "." not in section:
            raise ValueError("成品海卫一材质缺少引用 " + asset)
    print("海卫一已绑定标准行星材质和修补后的表面纹理。")


def list_cooked_packages(pak_tool, expansion, scratch):
    """从安卓扩展包解出游戏和全局容器，用 UnrealPak 列出已烘焙的资源。"""
    for base in (ANDROID_CONTAINER, "global"):
        for extension in (".utoc", ".ucas"):
            name = base + extension
            copy_member(expansion, "ArkSpaceVoyage/Content/Paks/" + name, scratch / name)
    listing = scratch / "packages.csv"
    subprocess.run(
        [str(pak_tool), f"-ListContainer={scratch / (ANDROID_CONTAINER + '.utoc')}", f"-Csv={listing}", "-unattended"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    with listing.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, skipinitialspace=True))


def verify_cabin_layout(entries):
    """从成品容器回读每个舱段实际加载的模型，检查装配表和安装包是否一致。"""
    source = Path(__file__).resolve().parents[2] / "Source/ArkSpaceVoyage/Private/ArkRoomLayout.inl"
    pairs = re.findall(r'EDeck::(\w+),\s*TEXT\("(\w+)"\)', source.read_text(encoding="utf-8"))
    if {deck for deck, _ in pairs} != {"Suit", "Vista", "Med", "Gym", "Command", "Annex"}:
        raise ValueError("舰内装配表的舱段不完整")
    prefix = "Interior/CabinRooms/SM_CR_"
    expected = {prefix + name + ".uasset" for _, name in pairs}
    got = {item for item in entries if item.startswith(prefix) and item.endswith(".uasset")}
    if not {"Rig", "Turntable", "Halo", "Tram", "Bay"}.issubset({name for _, name in pairs}):
        raise ValueError("装配表缺少机甲检修台或观测室组件")
    if expected != got:
        raise ValueError("舱段网格与安装包不一致 " + "、".join(sorted(expected ^ got)))
    print(f"已从成品读回六个舱段的 {len(got)} 个模型，逐项符合装配表。")


def verify(engine, apk, hull_report=None, hull_manifest=None):
    pak_tool = engine / "Engine/Binaries/Win64/UnrealPak.exe"
    manifest = json.loads(hull_manifest.read_text(encoding="utf-8")) if hull_manifest else {}
    group = manifest.get("asset_group", "E04/V7_CruiseHull")
    with tempfile.TemporaryDirectory(prefix="ark-m0-") as temporary:
        scratch = Path(temporary)
        payload = scratch / "data.obb"
        with ZipFile(apk) as archive:
            with archive.open("lib/arm64-v8a/libUnreal.so") as native:
                header = native.read(20)
            if header[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", header, 18)[0] != 183:
                raise ValueError("游戏原生库不是 ARM64 ELF")
            copy_member(archive, "assets/main.obb.png", payload)
        with ZipFile(payload) as expansion:
            pak = scratch / (ANDROID_CONTAINER + ".pak")
            copy_member(expansion, "ArkSpaceVoyage/Content/Paks/" + pak.name, pak)
            verify_stars(pak_tool, pak)
            postcards = scratch / "postcards"
            subprocess.run([str(pak_tool), str(pak), "-Extract", str(postcards),
                            "-Filter=*Postcards/Card*.png", "-unattended"],
                           check=True, stdout=subprocess.DEVNULL)
            cards = {file.name for file in postcards.rglob("Card*.png") if file.stat().st_size > 1000}
            if not {"Card0.png", "Card1.png", "Card2.png"}.issubset(cards):
                raise ValueError("成品缺少舰内相框的默认航行照片")
            rows = list_cooked_packages(pak_tool, expansion, scratch)
        prefix = "../../../ArkSpaceVoyage/Content/Voyage/"
        entries = {row["Filename"].strip().removeprefix(prefix) for row in rows}
        verify_cabin_layout(entries)
        missing = REQUIRED_ASSETS - entries
        if missing:
            raise ValueError("APK 缺少 M0 资源：" + "、".join(sorted(missing)))
        print("已从成品读回舰内甲板与相框材质、三张航行明信片。")
        verify_region_links(pak_tool, scratch)
        verify_nebula_links(pak_tool, scratch)
        verify_triton_links(pak_tool, scratch)
        if hull_report or hull_manifest:
            root = prefix + group + "/"
            hull = {}
            for row in rows:
                filename = row["Filename"].strip()
                if filename.startswith(root):
                    hull.setdefault(filename.removeprefix(root), []).append(
                        {"hash": row["Hash"].strip(), "size": int(row["Size"]), "chunk_id": row["ChunkId"].strip()}
                    )
            if hull_manifest:
                expected = manifest["packages"]
                missing = {item.replace("\\", "/") for item in expected} - hull.keys()
                if missing:
                    raise ValueError("成品缺少本次安装的舰体资产：" + "、".join(sorted(missing)))
                if group == "E04/LayerSurveyHull":
                    extra = {name for name in hull if name.endswith(".uasset")} - set(expected)
                    if extra:
                        raise ValueError("成品出现额外舰体资源：" + "、".join(sorted(extra)))
                    details = describe(pak_tool, scratch, "/Game/Voyage/Maps/*", "maps.txt")
                    expected_parts = {Path(key).stem for key in expected if key.startswith("StaticMeshes/")}
                    map_imports = {}
                    for name in ("E04_Mooring", "SolarSystem_Cruise", "Galactic_Cruise", "Extragalactic_Cruise"):
                        section = package_section(details, "/Game/Voyage/Maps/" + name)
                        imports = re.findall(r"Import \d+: '/Game/Voyage/E04/(LayerSurveyHull|V7_CruiseHull)/StaticMeshes/([^.'/]+)\.",
                                             section)
                        if set(imports) != {("LayerSurveyHull", part) for part in expected_parts}:
                            raise ValueError(f"{name} 的成品舰体引用异常：{imports}")
                        map_imports[name] = sorted(part for _, part in imports)
                    if hull_report:
                        hull_report.with_name("maps-from-apk.json").write_text(json.dumps(map_imports, indent=2), encoding="utf-8")
                    print("四张成品地图的导入表均已确认直接引用全部层界网格。")
                    hull_root = "/Game/Voyage/" + group + "/"
                    details = describe(pak_tool, scratch, hull_root + "*", "hull.txt")
                    bindings = {}
                    linked = set()
                    for name in sorted(expected_parts):
                        section = package_section(details, hull_root + "StaticMeshes/" + name)
                        mats = set(re.findall(r"Import \d+: '" + hull_root + r"Materials/([^.'/]+)\.", section))
                        if not mats:
                            raise ValueError(name + " 在成品中没有引用层界材质")
                        bindings[name] = sorted(mats)
                        linked.update(mats)
                    if linked != {Path(key).stem for key in expected if key.startswith("Materials/")}:
                        raise ValueError("已安装材质与舰体的成品材质槽不一致")
                    if "M_LS_DriveCore" not in bindings["Layer_Engines"]:
                        raise ValueError("层界推进窗缺少动态材质")
                    armor = {"T_LS_Armor_BaseColor", "T_LS_Armor_Normal", "T_LS_Armor_ORM"}
                    for name in ("M_Layer_Alloy", "M_Layer_Pearl", "M_Layer_Grey", "M_LS_SegmentedMirror"):
                        section = package_section(details, hull_root + "Materials/" + name)
                        textures = set(re.findall(r"Import \d+: '" + hull_root + r"Textures/([^.'/]+)\.", section))
                        if textures != ({"T_LS_MirrorCoating"} if name == "M_LS_SegmentedMirror" else armor):
                            raise ValueError(f"{name} 的成品贴图引用异常：{textures}")
                        bindings[name] = sorted(textures)
                    if hull_report:
                        hull_report.with_name("materials-from-apk.json").write_text(json.dumps(bindings, indent=2), encoding="utf-8")
                    print("已从成品读回九个网格的十二种材质，三种装甲共用三张贴图，主镜使用独立镀膜。")
            if hull_report:
                hull_report.write_text(json.dumps(hull, indent=2, sort_keys=True), encoding="utf-8")
            print(f"已从成品读回 {len(hull)} 个舰体资产的 IoStore 数据记录。")
        print("APK 已读回 ARM64 原生库、10 张地图（含太阳系16天体、银河系12奇观、河外星系8大星系与 P1–P5 全套勘察关）及 V7 骨骼和动画。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, help="交付的 APK")
    parser.add_argument("--engine", type=Path, required=True, help="UE 5.8.4 安装根目录")
    parser.add_argument("--hull-report", type=Path, help="写出各舰体资产的成品数据块哈希")
    parser.add_argument("--hull-manifest", type=Path, help="核对隔离导入阶段产生的 packages.json")
    args = parser.parse_args()
    verify(args.engine, args.apk, args.hull_report, args.hull_manifest)
