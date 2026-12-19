"""解析同一程序、相同镜头的 RHI 稳态读数。只做相对分析，不把编辑器固定步长当作手机帧率。"""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("路径",type=Path)
args=p.parse_args()
here=args.路径
raw=(here/"run.log").read_text("utf-8-sig",errors="replace")
report=json.loads((here/"取证.json").read_text("utf-8-sig"))
assert report["通过"] and report["模式"]=="garden"
assert not re.search(r"(?:LogMaterial: (?:Error|Warning): .*?(?:Hydro|D08Horizon)|保留同格原水培|水培件校验失败|舷窗行星读取失败|精修走查失败|Ensure condition failed)",raw)
for key in ("r.Mobile.ShadingPath:0","r.MobileHDR:1","r.Mobile.AntiAliasing:3","r.MSAACount:4","PCD3D_ES31"):
    assert key in raw,key
stats={}
interval=None
markers=re.compile("水培读数(开始|结束) (\\w+)")
pattern=re.compile(r"水培统计 样板=(\d) 坐标=([\d\./-]+) 朝向=([\d\./-]+) 绘制=(\d+) 图元=(\d+)")
for line in raw.splitlines():
    m=markers.search(line)
    if m:
        mode,tag=m.groups()
        if mode=="开始":
            assert interval is None
            interval=tag
            stats[tag]=[]
        else:
            assert interval==tag
            interval=None
    elif interval:
        m=pattern.search(line)
        if m:
            state,position,direction,draw,tris=m.groups()
            assert int(state)==int(interval.startswith("New"))
            pose=report["机位"][interval]
            assert math.dist(pose["足底米"],list(map(float,position.split('/'))))<.003
            yaw,pitch=map(float,direction.split("/"))
            assert abs(math.remainder(pose["偏航度"]-yaw,360))<.02 and abs(pose["俯仰度"]-pitch)<.02
            assert int(draw)>0 and int(tris)>0
            stats[interval].append((int(draw),int(tris)))
assert interval is None
def values(tag):
    group=stats[tag]
    assert len(group)>=4,(tag,len(group))
    return median(d for d,t in group),median(t for d,t in group),len(group)
shots=report["机位"]
pairs=[]
for tag,pose in shots.items():
    if not tag.startswith("Base"):
        continue
    name=tag[4:]
    other="New"+name
    target=shots[other]
    err=math.dist(pose["光心米"],target["光心米"])*1000
    assert err<30 and abs(math.remainder(pose["偏航度"]-target["偏航度"],360))<.01 and abs(pose["俯仰度"]-target["俯仰度"])<.01,(tag,err)
    line={"机位":name,"位置差毫米":round(err,2),"偏航度":pose["偏航度"],"俯仰度":pose["俯仰度"],
          "原图":pose["文件"],"新图":target["文件"]}
    if tag in stats:
        a,b,n=values(tag)
        c,d,m=values(other)
        line.update({"原绘制":a,"新绘制":c,"绘制差":c-a,"原图元":b,"新图元":d,"图元差":d-b,"原样本":n,"新样本":m})
    pairs.append(line)
assert len(pairs)>=15
for tag,v in shots.items():
    f=here/v["文件"]
    with f.open('rb') as stream:
        header=stream.read(24)
        assert header[:8]==bytes.fromhex('89504e470d0a1a0a') and int.from_bytes(header[20:24],'big')==720
        assert f.stat().st_size>5000
timing=re.findall(r"水培异步请求至装配前 ([0-9.]+) 毫秒，主线程装配 ([0-9.]+)",raw)
assert timing
tested=[v for v in pairs if "绘制差" in v]
result={"范围":"同一版本切换原格与新格，D3D11 ES3.1 移动前向，4× MSAA。显卡提交全帧计数含 HUD，统计各稳态时段中位数。固定步长不作为真机耗时。",
        "检查":len(report["检查"]),"换乘":len(report["换乘"]),"图片":len(shots),"同位对":len(pairs),"帧步长分母":report["步长"],
        "样板装配":report["装配"]["New"],"最大位置差毫米":max(v["位置差毫米"] for v in pairs),
        "绘制增量范围":[min(v["绘制差"] for v in tested),max(v["绘制差"] for v in tested)],
        "绘制增量中值":median(v["绘制差"] for v in tested),"主线程装配毫秒":[float(y) for x,y in timing],
        "数值":pairs,
        "原图哈希":{v["文件"]:hashlib.sha256((here/v["文件"]).read_bytes()).hexdigest() for v in shots.values()}}
(here/"同机位数据.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
with (here/"同机位数据.csv").open("w",encoding="utf-8-sig",newline="") as f:
    out=csv.DictWriter(f,fieldnames=list(max(pairs,key=len)))
    out.writeheader()
    out.writerows(pairs)
print({k:v for k,v in result.items() if k not in ("数值","原图哈希","样板装配")})
for row in tested:
    print(row["机位"],row["原绘制"],row["新绘制"],row["绘制差"],row["图元差"])
