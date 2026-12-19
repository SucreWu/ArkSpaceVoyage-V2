"""对照本地 7B 交付件、工程开工快照、UE 日志和补拍资料逐项取证。"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED

root = Path(__file__).resolve().parents[3]
source = root / "ArtSource/Derived/Interior/SuspendedCity/v014_7B"
capt = root / "Saved/Cabin/SuspendedCity"
base, here = capt / "v014_7B", capt / "v015_Refit02/Stage00"
original = here / "Original"
mobile = here / "Android"
review = Path(sys.argv[1])
apk = source / "ArkSpaceVoyage_D07_v014_7B.apk"
mib = 1<<20
out={}


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def size(folder):
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


out["执行依据"]={name:sha(review/name) for name in ("层界-全舰内景精修方案.html","层界-全舰内景精修清单-60项.csv","技术定案与交接单.md")}
with (review/"层界-全舰内景精修清单-60项.csv").open(encoding="utf-8-sig") as stream:
    tasks=list(csv.DictReader(stream))
assert len(tasks)==len({t["编号"] for t in tasks})==60 and all(len(t)==10 for t in tasks)
with (here/"Original.csv").open(encoding="utf-8-sig") as stream:
    files=list(csv.DictReader(stream))
assert all(sha(original/item["文件"])==item["Hash"].lower() for item in files)
out["已验快照数"]=len(files)
bundle={}
with ZipFile(source/"SC_D07_7B_Integration.zip") as z:
    for f in z.namelist():
        if not f.startswith("Files/") or f.endswith("/"):
            continue
        local=f[6:]
        snapshot=original/local.replace("Content/Voyage/Interior/","Interior/")
        bundle[local]=hashlib.sha256(z.read(f)).hexdigest()
        assert bundle[local]==sha(snapshot if snapshot.is_file() else root/local), local
out["集成件一致"]=bundle
cfg=(original/"Config/DefaultEngine.ini").read_text("utf-8-sig").splitlines()
expected=["r.Mobile.ShadingPath=0","r.MobileHDR=True","r.MSAACount=4","r.DynamicGlobalIlluminationMethod=0",
          "r.ReflectionMethod=0","r.AllowStaticLighting=False","bBuildForES31=True","bPackageDataInsideApk=True"]
assert all(key in cfg for key in expected)
out["工程基线"]=expected
digest=(mobile/"Before/原包.sha256").read_text("utf-8-sig").strip().split()[0].lower()
assert digest==sha(apk)==load(base/"Combined/Check/Release.json")["sha256"].lower()
out["原包"]={"哈希":digest,"字节":apk.stat().st_size, "本轮最高字节":min(apk.stat().st_size+150*mib,950*mib)}
with ZipFile(apk) as a:
    f=a.getinfo("assets/main.obb.png")
    assert f.compress_type==ZIP_STORED
    with ZipFile(a.open(f)) as obb:
        ucas=obb.getinfo("ArkSpaceVoyage/Content/Paks/ArkSpaceVoyage-Android_ASTC.ucas")
        assert ucas.compress_type==ZIP_STORED
        out["容器"]={f.filename:f.file_size, ucas.filename:ucas.file_size}
interior=original/"Interior"
people=interior/"SuspendedCity/People"
with (base/"Check/Package/packages.csv").open(encoding="utf-8-sig") as stream:
    chunks=[r for r in csv.DictReader(stream,skipinitialspace=True) if "/Interior/SuspendedCity/People/" in r["Filename"]]
out["角色字节"]={"内景源目录":size(interior),"角色源目录":size(people),"双网格源文件":sum(f.stat().st_size for f in people.glob("SK_*.uasset")),
              "角色烹饪体积":sum(int(c["Size"]) for c in chunks),"角色压缩体积":sum(int(c["CompressedSize"]) for c in chunks),
              "限额":10*mib,"至少缩减":size(people)-10*mib}
maps=[{"资产":Path(c["Filename"]).name,"块":c["ChunkId"],"盘偏移":int(c["OffsetOnDisk"]),"尺寸":int(c["Size"])} for c in chunks if c["ChunkType"]=="MemoryMappedBulkData"]
assert len(maps)==2
out["映射块"]=maps
backends={}
for key,folder,platform in [("OpenGL ES","GL7B","OPENGL_ES3_1_ANDROID"),("Vulkan","VK7B2","VULKAN_ES3_1_ANDROID")]:
    d=mobile/folder
    info=load(d/"现场.json")
    log=(d/"run.log").read_text(encoding="utf-8-sig",errors="replace")
    assert info["完成"] and info["包哈希"]==digest
    assert 'shaderplatform="'+platform+'"' in log
    assert all(s+' = "' +v+'"' in log for s,v in (("r.MSAACount","4"),("r.Mobile.AntiAliasing","3"),("r.MobileHDR","1"),("r.Mobile.ShadingPath","0")))
    assert "OpenMappedEx failed on: "+ucas.filename in log
    for item in maps:
        assert "0x%016x, size: %d"%(item["盘偏移"],item["尺寸"]) in log.lower()
        assert "Memory map bulk data from chunk '%s', offset '0', size '%d' FAILED"%(item["块"],item["尺寸"]) in log
    assert info["图像"]["B"]["中央近黑百分比"]>99.8 if key=="OpenGL ES" else info["图像"]["B"]["中央近黑百分比"]<1
    backends[key]={"目录":folder,"后端":platform,"进程":info["进程"],"图像":info["图像"],"原始日志哈希":sha(d/"run.log")}
out["原包实测"]=backends
ports=load(here/"Ports7B/取证.json")
assert ports["通过"] and len(ports["换乘"])==4
out["客梯"]={k:ports["机位"][k] for k in ("Front","Back","Side","Wall","WallPush","Return08","Return06")}
assert all(out["客梯"][k]["动作"]=="前往生态区" for k in ("Front","Back","Side","WallPush","Return08"))
assert out["客梯"]["Wall"]["光心米"]==out["客梯"]["WallPush"]["光心米"]
pairs=load(here/"Orbit7B/机位对照.json")
assert len(pairs)==10 and all(x["位置误差毫米"]==0 and sha(here/"Orbit7B"/x["新图"])==x["新图哈希"] for x in pairs)
out["原图"]={"必拍":sum(x["类型"]=="必拍" for x in pairs),"补齐":sum(x["类型"]!="必拍" for x in pairs),
             "旧线检查":len(load(here/"Orbit7B/result.json")["checks"]), "新线检查":len(ports["检查"])}
out["历史定位"]=load(here/"历史复核/帧时归因.json")["长帧定位"]
if (mobile/"VK5/帧时归因.json").exists():
    out["本轮五次往返"]=load(mobile/"VK5/帧时归因.json")["整段"]
(here/"开工核对.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print("快照",len(files),"集成件",len(bundle),"包体",out["原包"]["字节"]/mib,"上限",out["原包"]["本轮最高字节"]/mib)
print("双后端两块偏移与错误日志逐字节对应", maps)
print(out["原图"],out.get("本轮五次往返","往返待补"))
