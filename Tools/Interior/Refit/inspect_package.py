"""核对单包签名、工程差异、IoStore 清单、ASTC 图块和本轮增量。不会安装或改动任何设备。"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from verify_native import verify as verify_native
import re
import shutil
import subprocess as sp
import sys
from zipfile import ZipFile,ZIP_STORED

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("build",type=Path)
parser.add_argument("--tools",type=Path,required=True,help="安卓 SDK 的构建工具目录")
parser.add_argument("--engine",type=Path,required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/"Tools/M0"))
import verify_android_package as m0
base=root/"ArtSource/Derived/Interior/SuspendedCity/v014_7B/ArkSpaceVoyage_D07_v014_7B.apk"
here=args.build
check=here/"Check"
info=json.loads((here/"构建.json").read_text("utf-8-sig"))
game=Path(info["工程"]).parent
apk=Path(info["安装包"])
path="Content/Voyage/Interior/Hydroponics"
names={f.name for f in (game/path).glob("*.uasset")}
tools=args.tools
mib=1<<20
data={}


def need(test,msg):
    if not test:
        raise RuntimeError(msg)


def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def cmd(*args):
    p=sp.run([str(a) for a in args],capture_output=True,timeout=1100)
    need(p.returncode==0,p.stderr.decode("utf8",errors="replace")[-550:])
    return p.stdout.decode("utf8",errors="replace")


def identity(source):
    signed=cmd(tools/"apksigner.bat","verify","--print-certs",source)
    proofs=re.findall(r"Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})",signed)
    need(len(proofs)==1,"签名必须有效且签发证书唯一")
    badging=cmd(tools/"aapt.exe","dump","badging",source)
    meta=re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'",badging)
    need(meta and meta[1]=="com.arkspacevoyage.v2" and "native-code: 'arm64-v8a'" in badging,"包名或架构不符")
    return {"包名":meta[1],"证书":proofs[0].lower(),"版本号":int(meta[2]),"版本名":meta[3],"架构":"arm64-v8a"}


def samples():
    with (check/"输入快照.csv").open(encoding="utf-8-sig") as s:
        rows=list(csv.DictReader(s))
    for row in rows:
        need(row["SHA256"].lower()==digest(root/row["文件"]),"项目源文件已变更 "+row["文件"])
    return len(rows)


def read_contents():
    pack=args.engine/"Engine/Binaries/Win64/UnrealPak.exe"
    name=m0.ANDROID_CONTAINER
    items=game/"Saved/StagedBuilds/Android_ASTC/ArkSpaceVoyage/Content/Paks"
    listing=check/"单包清单.csv"
    with ZipFile(apk) as archive:
        entry=archive.getinfo("assets/main.obb.png")
        need(entry.compress_type==ZIP_STORED,"内部扩展包不符合基线")
        with archive.open(entry) as stream, ZipFile(stream) as layer:
            if not (items/(name+".utoc")).is_file():
                items=check/"回读"
                items.mkdir(exist_ok=True)
                rows=m0.list_cooked_packages(pack,layer,items)
                shutil.copyfile(items/"packages.csv",listing)
                extract(pack,items)
                return rows
            for ext in (".utoc",".ucas"):
                inner=layer.getinfo("ArkSpaceVoyage/Content/Paks/"+name+ext)
                need(inner.file_size==(items/(name+ext)).stat().st_size,"容器长度差异 "+ext)
                with layer.open(inner) as stream:
                    actual=hashlib.file_digest(stream,"sha256").hexdigest()
                need(actual==digest(items/(name+ext)),"包内容器与构建清单不一致 "+ext)
                data["包内"+ext]=actual
    extract(pack,items)
    cmd(pack,"-ListContainer="+str(items/(name+".utoc")),"-Csv="+str(listing),"-unattended")
    with listing.open(encoding="utf-8-sig",newline="") as s:
        return list(csv.DictReader(s,skipinitialspace=True))


def extract(pack,items):
    result=check/"样板拆包"
    result.mkdir(exist_ok=True)
    file=items/(m0.ANDROID_CONTAINER+".utoc")
    raw=cmd(pack,file,"-Extract",result,"-Filter=*Hydroponics*","-unattended")
    (check/"样板拆包.log").write_text(raw,encoding="utf8")
    need(len(list(result.rglob('*.uheader')))==10,"核对 10 个包头失败")


def texture(name):
    folder=check/"样板拆包/ArkSpaceVoyage"/path
    pieces=sorted(folder.glob(name+".*"))
    need(pieces,"缺少贴图烹饪物 "+name)
    sizes={f.suffix:f.stat().st_size for f in pieces}
    formats=set()
    for f in pieces:
        if f.suffix==".uexp":
            payload=f.read_bytes()
            formats.update(s.decode("ascii") for s in re.findall(rb"(PF_[A-Za-z0-9_]{3,34})\x00",payload))
    print("像素格式",name,formats,sizes,flush=True)
    need(formats=={"PF_ASTC_6x6"},f"{name} 未取得 6×6 的压缩证据 {formats} {sizes}")
    return {"格式":sorted(formats),"文件字节":sizes,"顶级纹理字节":((1024+5)//6)**2*16}


def group(chunks):
    return {"块数":len(chunks),"未压缩":sum(int(r["Size"]) for r in chunks),
            "压缩后":sum(int(r["CompressedSize"]) for r in chunks)}


need(info["退出码"]==0 and len(names)==10,"构建失败或样板资产数有误")
need(base.stat().st_size==819253087 and digest(base)=="0c814ffa98db4326e7963f69b4add3fb3ddd23fa18878fa05f3d9a1484ce9343","7B 基线有变化")
need(apk.stat().st_size<=min(base.stat().st_size+150*mib,950*mib),"增量或总包超出预算")
need("APK 已读回 ARM64 原生库、10 张地图" in (check/"M0.log").read_text(encoding="utf-8-sig"),"M0 回读记录不完整")
data["输入一致"]=samples()
print("工程输入已核对",data["输入一致"],flush=True)
a,b=identity(base),identity(apk)
need(a["证书"]==b["证书"] and b["版本号"]>=a["版本号"],"设备不可同签名覆盖")
data["基线签名"]=a
data["新包签名"]=b
print("版本和签名通过",b["证书"][:12],flush=True)
rows=read_contents()
selected=[r for r in rows if "/Interior/Hydroponics/" in r["Filename"]]
back={Path(v["Filename"]).name for v in selected if v["Filename"].endswith(".uasset")}
need(names==back,"成品清单中有差异 "+str(sorted(names^back)))
items={}
for n in sorted(names):
    key=Path(n).stem
    matches=[v for v in selected if Path(v["Filename"]).name.startswith(key+".")]
    items[n]=group(matches)
    if n.startswith("T_"):
        items[n].update(texture(key))
data["项目资产"]=items
data["样板合计"]=group(selected)
people=[r for r in rows if "/Interior/SuspendedCity/People/" in r["Filename"]]
data["双人目录"]=group(people)
data["双人映射块"]=[{"文件":Path(r["Filename"]).name,"块号":r["ChunkId"],"尺寸":int(r["Size"]),"偏移":int(r["OffsetOnDisk"])}
                   for r in people if ".m.ubulk" in r["Filename"]]
data["地图"]=sorted(r["Filename"].split("/")[-1] for r in rows if "/Voyage/Maps/" in r["Filename"] and r["Filename"].endswith(".umap"))
need(len(data["地图"])>=10,"缺少地图")
data["着色库"]=sorted(r["Filename"].split("/")[-1] for r in rows if "ShaderArchive-ArkSpaceVoyage" in r["Filename"])
for api in ("GLSL_ES3_1_ANDROID","VULKAN_ES3_1_ANDROID"):
    need(any(api in s for s in data["着色库"]),"缺少着色库 "+api)
if info.get("复用构建"):
    earlier=json.loads((here.parent/info["复用构建"]/"Check/样板校验.json").read_text(encoding="utf8"))
    for key in ("包内.utoc","包内.ucas","着色库","地图","样板合计","双人映射块"):
        need(data.get(key) and data[key]==earlier[key],"复用的资源与第一包出现不同 "+key)
    data["容器复用已验"]=info["复用构建"]
data["原生映像"]=verify_native(here)
data["摘要"]=digest(apk)
need(info["SHA256"].lower()==data["摘要"],"交付文件在构建后发生变更")
data.update({"原包":base.stat().st_size,"成品":apk.stat().st_size,"差额":apk.stat().st_size-base.stat().st_size,
             "双门槛余量":min(base.stat().st_size+150*mib,950*mib)-apk.stat().st_size})
(check/"样板校验.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
print("单包校验通过，包体字节",data["成品"],"变化",data["差额"],"样板占用",data["样板合计"])

