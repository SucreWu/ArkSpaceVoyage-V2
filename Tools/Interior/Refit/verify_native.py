"""比较安卓归档的未剥离库与 APK 的 ARM64 原生映像，核对构建标识和可执行段。"""
from pathlib import Path
import hashlib
import struct
import json
import sys
from zipfile import ZipFile

def parse(stream):
    head=stream.read(64)
    if not head.startswith(b"\x7fELF\x02\x01") or struct.unpack_from("<H",head,18)[0]!=183:
        raise ValueError("原生库不是 ARM64 ELF")
    start=struct.unpack_from("<Q",head,32)[0]
    width,count=struct.unpack_from("<HH",head,54)
    stream.seek(start)
    parts=[]
    for _ in range(count):
        kind,flags,offset,addr,physical,size,memory,boundary=struct.unpack_from("<IIQQQQQQ",stream.read(width))
        if (kind==4 or (kind==1 and flags&1)) and size>0:
            parts.append((offset,size,kind,addr))
    result={"构建标识":"","执行段":[]}
    for offset,size,kind,addr in sorted(parts):
        stream.seek(offset)
        if kind==4:
            remain=stream.read(size)
            while len(remain)>=12:
                n,s,t=struct.unpack_from("<III",remain)
                pos=12+((n+3)&~3)
                if t==3 and remain[12:12+n].rstrip(b"\x00")==b"GNU":
                    result["构建标识"]=remain[pos:pos+s].hex()
                remain=remain[pos+((s+3)&~3):]
        else:
            digest=hashlib.sha256()
            left=size
            while left>0:
                packet=stream.read(min(2**20,left))
                if not packet:
                    raise ValueError("原生可执行段数据不完整")
                digest.update(packet)
                left-=len(packet)
            result["执行段"].append({"虚拟地址":addr,"长度":size,"SHA256":digest.hexdigest()})
    if not result["构建标识"] or not result["执行段"]:
        raise ValueError("原生库缺少构建标识或可执行段")
    return result

def verify(directory):
    data=json.loads((directory/"构建.json").read_text(encoding="utf-8-sig"))
    files=list((directory/"Archive").rglob("libUnreal.so"))
    if len(files)!=1:
        raise ValueError("归档库数量异常")
    with ZipFile(data["安装包"]) as outer,outer.open("lib/arm64-v8a/libUnreal.so") as stream:
        packed=parse(stream)
    with files[0].open("rb") as stream:
        native=parse(stream)
    if packed!=native:
        raise ValueError("APK 可执行段与归档不同 "+str((packed,native)))
    if "复用构建" in data:
        parent=directory.parent/data["复用构建"]
        old=json.loads((parent/"Check/原生映像.json").read_text(encoding="utf-8-sig"))
        if old["构建标识"]==packed["构建标识"] or old["执行段"]==packed["执行段"]:
            raise ValueError("本轮未载入更新后的原生代码")
    (directory/"Check/原生映像.json").write_text(json.dumps(packed,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("原生代码与归档的构建标识和可执行段相同",packed["构建标识"],flush=True)
    return packed
if __name__=="__main__":
    verify(Path(sys.argv[1]))
