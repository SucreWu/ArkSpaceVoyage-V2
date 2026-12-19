"""将故障副本和原始 7B 的同位水培近景比对。仅用于检查保底逻辑，不代替正常运行验收。"""
from pathlib import Path
import hashlib
import json
import math
import re
import shutil
import sys

import numpy as np
from PIL import Image

def need(condition,text):
    if not condition:
        raise ValueError(text)

def load(folder):
    return json.loads((folder/"取证.json").read_text("utf-8-sig"))

def image(file):
    with Image.open(file) as src:
        need(src.size==(1280,720),"未获得预期分辨率")
        pixels=np.array(src.convert("RGB"),dtype=np.int16)
    # 取中段，分别检查原苗轮廓和窗内蓝色行星仍然可见。仅作缺件回退检测。
    region=pixels[165:512,95:1185]
    r,g,b=region.transpose(2,0,1)
    return (g>r+25)&(g>b+18),int(((b>r+60)&(b>g+22)).sum())

def audit(source,ref,dest,missing,basis,dll):
    raw=(source/"run.log").read_text(encoding="utf8",errors="replace")
    old,new=load(ref),load(source)
    need(old["通过"] and new["通过"] and old["模式"]==new["模式"]=="ports","未完成客梯走查")
    need(new["步长"]==old["步长"] and new["检查"]==old["检查"] and len(new["换乘"])==4 and
         len(new["机位"])==len(old["机位"])==21 and "正常离舰" in new["检查"],"故障运行存在检查缺失")
    cause={"SM_HydroHeart":"水培件校验失败","M_D08Horizon":"舷窗行星读取失败，恢复简版"}[missing]
    need(cause in raw and "保留同格原水培" in raw and "水培样板就绪" not in raw,"并未触发预期回退")
    need(not re.search("Ensure condition failed|Fatal error:|Assertion failed|精修走查失败",raw),"有意外的引擎错误")
    probes=re.findall("水培统计 样板=([01])",raw)
    need(probes and set(probes)=={"0"},"回退后仍装配了部分样板")
    shots={}
    for k in ("Cell","SideRack","Window","Reverse","Return08"):
        before,after=old["机位"][k],new["机位"][k]
        delta=math.dist(before["光心米"],after["光心米"])*1000
        need(before["舱段"]==after["舱段"] and delta<1 and abs(before["偏航度"]-after["偏航度"])<.01
             and abs(before["俯仰度"]-after["俯仰度"])<.01,"参照视角不符 "+k)
        file=source/after["文件"]
        green,blue=image(file)
        origin,_=image(ref/before["文件"])
        info={"文件":file.name,"SHA256":hashlib.sha256(file.read_bytes()).hexdigest(),"位置差毫米":round(delta,3)}
        if k in ("Cell","SideRack"):
            ratio=int(np.sum(origin & green))/max(1,int(origin.sum()))
            info.update({"7B绿叶色域像素":int(origin.sum()),"回退同色域像素":int(green.sum()),"原绿叶区域重合率":round(ratio,5)})
            need(ratio>.95,"原植株区域需人工核对")
        if k=="Window":
            info.update({"蓝色像素":blue})
            need(blue>10000,"未看到简版行星")
        shutil.copyfile(file,dest/file.name)
        shots[k]=info
    evidence={"场合":"故意漏拷资产的独立 UE 移动预览副本，原工程及交付包完整","未复制":missing,"原工程文件摘要":basis.lower(),
              "编辑器模块":dll.lower(),"预期日志":cause,"观察":"回退原格，简版行星，不替换整套窗框",
              "保底读数":len(probes),"检查":new["检查"],"机位数":len(new["机位"]),"换乘":new["换乘"],
              "机位":shots,"区域":"1280×720 无 HUD 的水培与窗边图，x 从 95 到 1184，y 从 165 到 511，绿叶检测 G-R>25 且 G-B>18，蓝色检测 B-R>60 且 B-G>22，颜色只用于定位。"}
    (dest/"缺件回退.json").write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("独立副本回退复核",missing,len(new["检查"]),"项",len(new["机位"]),"机位",len(probes),"次采样")

if __name__=="__main__":
    audit(*(Path(s) for s in sys.argv[1:4]),*sys.argv[4:])
