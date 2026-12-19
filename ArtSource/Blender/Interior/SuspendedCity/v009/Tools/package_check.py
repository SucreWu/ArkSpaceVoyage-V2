"""核实本次独立开发包、签名、二进制架构和实际封装资源，不启动或覆盖手机应用。"""
from pathlib import Path
from zipfile import ZipFile
import sys, os, re, json, subprocess, hashlib, struct, zlib

def cmd(*args):
    p=subprocess.run([str(a) for a in args],capture_output=True)
    out=(p.stdout+b'\n'+p.stderr).decode('utf-8','replace')
    if p.returncode:raise RuntimeError(out[-2200:])
    return out

def hash_file(path):
    h=hashlib.sha256()
    crc=0
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
            crc=zlib.crc32(chunk,crc)
    return (h.hexdigest(),crc)

root=Path(__file__).resolve().parents[1]
apk=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=True,parents=True)
sdk=Path(os.environ['ANDROID_HOME'])/'build-tools/36.0.0'
upak=Path(os.environ['UE_ROOT'])/'Engine/Binaries/Win64/UnrealPak.exe'
def write(name,data):
    target=out/name
    if not isinstance(data,str):data=json.dumps(data,ensure_ascii=False,indent=2)
    target.write_text(data,encoding='utf-8')
def value(text,rule):
    m=re.search(rule,text)
    if not m:raise RuntimeError('缺少安装清单字段 '+rule)
    return m[1]
def list_obb(bundle):
    return {f.filename.rsplit('/',1)[-1]:dict(bytes=f.file_size,crc=f.CRC) for f in bundle.infolist() if f.filename.lower().endswith(('.pak','.utoc','.ucas'))}
badging=cmd(sdk/'aapt.exe','dump','badging',apk)
signature=cmd(sdk/'apksigner.bat','verify','--verbose',apk)
manifest=cmd(sdk/'aapt.exe','dump','xmltree',apk,'AndroidManifest.xml')
write('badging.txt',badging)
write('signature.txt',signature)
pkg=value(badging,r"package: name='([^']+)'")
assert pkg=='com.arkspacevoyage.d07slice.v009' and 'com.arkspacevoyage.v2' not in manifest
summary=dict(package=pkg,sha256=hash_file(apk)[0],bytes=apk.stat().st_size,profile='Development',platform='Android_ASTC',
    minSdk=value(badging,r"sdkVersion:'(\d+)'"),targetSdk=value(badging,r"targetSdkVersion:'(\d+)'"),
    launcher=value(badging,r"launchable-activity: name='([^']+)'"),signatureVerified=True,verifiedOnPhone=False)
with ZipFile(apk) as app:
    lib=app.getinfo('lib/arm64-v8a/libUnreal.so')
    with app.open(lib) as f:head=f.read(32)
    assert head[:5]==b'\x7fELF\x02' and struct.unpack_from('<H',head,18)[0]==183
    summary.update(abi='arm64-v8a',libraryBytes=lib.file_size)
    payloads=[e for e in app.infolist() if e.filename.startswith('assets/') and '.obb' in e.filename]
    assert len(payloads)==1,'未找到唯一的内置数据包'
    data=payloads[0]
    summary.update(payload=data.filename,payloadBytes=data.file_size)
    with app.open(data) as payload,ZipFile(payload) as obb:
        members=list_obb(obb)
        if obb.testzip():raise RuntimeError('数据包校验失败')
    if app.testzip():raise RuntimeError('应用包校验失败')
    summary['crcOk']=True
stage=root/'Saved/StagedBuilds/Android_ASTC/D07Slice/Content/Paks'
if not stage.is_dir():
    options=list((root/'Saved/StagedBuilds').glob('Android*/D07Slice/Content/Paks'))
    assert len(options)==1
    stage=options[0]
for k,v in members.items():
    fn=stage/k
    assert fn.is_file() and fn.stat().st_size==v['bytes'],k
    sha,crc=hash_file(fn)
    assert crc==v['crc']
    v['sha256']=sha
summary['sameAsStagedFiles']=members
assert any(k.endswith('.ucas') for k in members)
pak=next(stage/k for k in members if k.endswith('.pak') and 'D07Slice' in k)
utoc=next(stage/k for k in members if k.endswith('.utoc') and 'D07Slice' in k)
print('已比对安装包内数据及暂存文件',list(members))
items=cmd(upak,pak,'-List','-UTF8Output',f'-abslog={out}/PakReader.log')
write('Survey.txt','\n'.join(x for x in items.splitlines() if 'Survey/' in x or 'ShaderArchive-' in x))
for key in ('views','layout','actions','slots'):
    if 'survey/'+key+'.json' not in items.lower().replace('\\','/'):
        raise RuntimeError('包内缺装配表 '+key)
toc=out/'container.csv'
cmd(upak,'-ListContainer='+str(utoc),'-Csv='+str(toc),'-UTF8Output',f'-abslog={out}/IoReader.log')
inventory=toc.read_text(encoding='utf-8-sig',errors='replace').lower().replace('\\','/')
needed=[f.stem for f in (root/'Content/D07').rglob('*.uasset')]+['D07Morning']
missing=[x for x in needed if x.lower() not in inventory]
if missing:raise RuntimeError('容器清单缺少 '+str(missing))
for clip in ('as_clerk','as_guest'):
    assert ('/people/'+clip+'.m.ubulk') in inventory,clip
summary.update(animPayloads=['AS_Clerk.m.ubulk','AS_Guest.m.ubulk'],assetCount=len(needed),surveyCount=4,map='/Game/Maps/D07Morning',textureEncoding='ASTC')
write('package.json',summary)
print('包名、签名、架构、内置容器、场景资产和四份装配表核对完成',len(needed),summary['sha256'])
