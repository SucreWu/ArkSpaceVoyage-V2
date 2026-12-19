"""核对工程与打包输入，生成只含本轮增量的工程交接包，并从 ZIP 回读每一项。"""
import ast
import csv
from pathlib import Path
import difflib
import hashlib
import os
import json
import sys
from zipfile import ZipFile,ZIP_DEFLATED

kit=Path(__file__).resolve().parent
repo=kit.parents[2]
work=repo/"Saved/Cabin/SuspendedCity/v015_Refit02"
pre=work/"Stage00"
out=Path(os.environ["ARK_REFIT_OUT_DIR"])
drop=Path(os.environ["ARK_REFIT_DROP"])
root=repo/"ArtSource/Blender/Interior/Hydroponics/v015_Refit02"
assets=repo/"Content/Voyage/Interior/Hydroponics"
code=repo/"Source/ArkSpaceVoyage/Private"
previous=["ArkCameraPawnInterior.cpp","ArkAnnex.cpp","ArkInterior.h"]
added=["ArkHydroCell.h","ArkHydroCell.cpp","ArkHydroLayout.inl","ArkPorthole.cpp"]
text_ext={".py",".ps1",".hlsl",".cpp",".h",".inl",".c",".md",".obj",".json",".html",".css",".js"}
art_ext={".obj",".png",".fbx",".arm",".blend",".npy",".json",".md"}
read=lambda f:json.loads(f.read_text(encoding="utf-8-sig"))
def need(o,message):
    if not o:
        raise ValueError(message)
def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()
def original(file):
    return pre/"Original"/file.relative_to(repo)
def load_manifest(file,key):
    with file.open(encoding="utf-8-sig",newline="") as stream:
        return {Path(r["文件"]).as_posix():r[key].lower() for r in csv.DictReader(stream)}
def prepare():
    old=load_manifest(pre/"Original.csv","Hash")
    built=load_manifest(drop/"Check/输入快照.csv","SHA256")
    files=[code/name for name in previous+added]
    chunks=[]
    selected={}
    for p in files:
        name=p.relative_to(repo).as_posix()
        before=[]
        if p.name in previous:
            first=original(p)
            need(first.exists() and sha(first)==old[name],"开工件无法核对 "+name)
            selected["Before/"+name]=first
            before=first.read_text("utf-8-sig").splitlines(keepends=True)
        else:
            need(name not in old,"新件与既有文件冲突 "+name)
        after=p.read_text("utf-8-sig").splitlines(keepends=True)
        chunks.extend(difflib.unified_diff(before,after,fromfile="a/"+name if before else "/dev/null",tofile="b/"+name,n=3))
    changed=set(name for name,digest in built.items() if old.get(name)!=digest)
    actual={p.relative_to(repo).as_posix() for p in files}
    cooked={p.relative_to(repo).as_posix() for p in assets.glob("*.uasset")}
    need(len(cooked)==10 and changed==actual|cooked,"存在其他输入差异 "+str(changed.symmetric_difference(actual|cooked)))
    for name,digest in built.items():
        need(sha(repo/name)==digest,"打包后输入有变化 "+name)
    for p in files+sorted(assets.glob("*.uasset"))+[s for s in sorted(root.rglob("*")) if s.is_file() and s.suffix in art_ext]+[s for s in sorted(kit.rglob("*")) if s.is_file() and s.suffix in text_ext]:
        entry=p.relative_to(repo).as_posix()
        need(".." not in Path(entry).parts and not p.is_symlink() and p.stat().st_size>0,"文件无效 "+entry)
        if p.suffix in text_ext:
            t=p.read_text("utf-8-sig")
            need("\ufffd" not in t,"编码异常 "+entry)
            if p.suffix==".py":ast.parse(t,filename=entry)
        selected["Files/"+entry]=p
    ids=[v for v in read(root/"asset-manifest.json")["assets"]]
    need(len(ids)==12 and all(sha(repo/a["path"])==a["sha256"] and ("Files/"+a["path"]) in selected for a in ids),"美术件清单不一致")
    for entry in ids:
        for source in entry["source"]["prompt_or_source_record"]:
            need("Files/"+source in selected,"缺漏美术源件 "+source)
    return selected,"".join(chunks),built

def export():
    selected,diff,built=prepare()
    report={k:{"字节":p.stat().st_size,"SHA256":sha(p)} for k,p in selected.items()}
    print("交付前核对通过，本次 7 个 C++ / 头文件，10 个 UE 资产，附源工程、工具和 3 个原件。合计",len(selected))
    if "--check" in sys.argv:
        return
    data=read(drop/"Check/样板校验.json")
    meta={"版本":"v015_Refit02","工程":"ArkSpaceVoyage-V2","底版":"v014_7B",
          "样板APK":data["摘要"],"类型":"开发验证，首样待实体手机复核","文件":report,"打包输入":built}
    instructions="""# 层界 · D08 单格水培首样工程增量

本包只含增量，请以同一份 UE 5.8.4 和 v014_7B 全量工程为底。压缩包里无玩家档案、密码、签名私钥、安装包或预编译引擎。

1. 在独立工作副本将 Before 的三项与现有同名文件做 SHA-256 比较。若不一致，逐处合并「本次源码差异.patch」，避免覆盖现有修改。出现同名新增文件也应先对照。
2. Files 按工程相对路径排列。复制 7 个源文件、10 个 Content 资产、ArtSource 制作源件和 Tools/Interior/Refit。Content 和多数 ArtSource 默认不受 Git 跟踪，不能漏拷。
3. 参考 Files/Tools/Interior/Refit/README.md 校验杯位、重建编辑器并跑移动预览和旧线回归。正常集成本包无需重新导入 uasset。原始执行截图、视频、安卓包与测试说明在评审交付目录。
4. 回看原景时单次启动传入 -dpcvar=ark.Interior.HydroPilot=0。需要彻底撤销时仅在独立副本核对之后恢复三件原件，另存本包新增项后重建，勿整体重置含其他工作的工程。

清单内的打包输入记录本次实际构建的源码、配置和 D08 专用资产。文件清单按包内路径登记原字节数和 SHA-256。默认入口仍是晨昏街。实体手机验证未签收。
"""
    location=out/"D08-首样工程增量.zip"
    staging=out/"D08-首样工程增量.核验中"
    need(not staging.exists(),"保留现有待验文件")
    with ZipFile(staging,"x",compression=ZIP_DEFLATED,compresslevel=5) as z:
        for entry,path in selected.items():
            z.write(path,entry)
        z.writestr("本次源码差异.patch",diff)
        z.writestr("接入前先读.md",instructions)
        z.writestr("文件清单.json",json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    with ZipFile(staging) as z:
        need(z.testzip() is None and len(set(z.namelist()))==len(z.namelist())==len(selected)+3,"压缩包损坏或路径重复")
        back=json.loads(z.read("文件清单.json"))
        need(meta==back,"清单回读不一致")
        for entry,obj in back["文件"].items():
            need(hashlib.sha256(z.read(entry)).hexdigest()==obj["SHA256"],"压缩内容有变 "+entry)
    if location.exists():
        with ZipFile(location) as previous_zip:
            prev=json.loads(previous_zip.read("文件清单.json"))
            need(prev["版本"]==meta["版本"] and prev["样板APK"]==meta["样板APK"],"已有不同版本的交付包")
    staging.replace(location)
    print("ZIP 完整性和每个文件 SHA-256 验证通过",location.stat().st_size,sha(location))
if __name__=="__main__":
    export()
