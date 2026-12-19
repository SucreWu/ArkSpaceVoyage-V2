"""通过实际分组边界关联墙钟间隔和异步线程计数，保留行号，不能用组末日志时间代替组内帧时间。"""
import argparse
import collections
import csv
import json
import math
import re
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("directory", type=Path)
parser.add_argument("--history", type=Path)
parser.add_argument("--dest", type=Path)
args = parser.parse_args()
path=args.directory.resolve()
dest=args.dest or path
dest.mkdir(parents=True,exist_ok=True)
log=(path/"run.log").read_text(encoding="utf-8",errors="replace").splitlines()
pattern=re.compile(r"^\s*(\d+\.\d+)\s+\d+\s+.+?漫游采样 场景=(\S+) 常驻=([\d.]+) 帧=([\d.,/]+)")
frames=[]
events=[]
stamp=None
for idx,line in enumerate(log,1):
    found = re.match(r"^\s*(\d+\.\d+)\s+.*?Display: ((?:舱段组件注册与网格提交|客梯复用舱段|舱段几何生成|悬海城已就绪).*)", line)
    if found:
        events.append({"安卓秒":float(found[1]),"行号":idx, "事件":found[2]})
    match=pattern.search(line)
    if not match:
        continue
    t=float(match[1])
    start=stamp
    for order,group in enumerate(match[4].strip(",").split(","),1):
        elapsed,game,render,gpu=map(float,group.split("/"))
        if order>1 and start is not None:
            start+=elapsed/1000
        frames.append({"行号":idx,"组内":order,"安卓秒":round(start,4) if start is not None else None,
                       "场景":match[2],"内存":float(match[3]),"间隔":elapsed,"主线程":game,"渲染线程":render,"GPU":gpu})
    stamp=t
assert frames
if args.history:
    rows=list(csv.DictReader(args.history.open(encoding="utf-8-sig")))
    select={(int(x["原始行"]),int(x["组内序号"])):int(x["轮次"]) for x in rows}
    indices=[n for n,f in enumerate(frames) if (f["行号"],f["组内"]) in select]
    assert len(indices)==len(rows)
    trips=list(csv.DictReader((path/"trips.csv").open(encoding="utf-8-sig")))
    begin,end=[float(trips[i]["安卓秒"]) for i in (0,-1)]
else:
    meta=json.loads((path/"现场.json").read_text(encoding="utf-8-sig"))
    assert meta["完成"]
    marks=meta["采集"]
    turns=[x["开始"] for x in marks if x["事件"]=="tap 248 88" and "开始" in x]
    assert turns and turns==sorted(turns)
    begin=turns[0]
    end=marks[-1]["时间"]
    indices=[n for n,f in enumerate(frames) if f["间隔"]>500 and f["安卓秒"] and begin<=f["安卓秒"]<=end]
    select={}
interval=[f for f in frames if f["安卓秒"] and begin<=f["安卓秒"]<=end]
hitches=[]
for n in indices:
    f=frames[n]
    t=f["安卓秒"]
    previous=[e for e in events if e["安卓秒"]<=t and ("复用" in e["事件"] or "注册" in e["事件"])]
    e=previous[-1] if previous else None
    # 由登舰输入确定轮号，首个“进舰”帧本身也属于这一轮。旧版带明细的采集仍采用原始轮号。
    trip=select[(f["行号"],f["组内"])] if args.history else sum(t>=start for start in turns)
    assert trip>0
    hitches.append(dict(f,轮次=trip,
                        下帧主线程=frames[n+1]["主线程"],下帧渲染线程=frames[n+1]["渲染线程"],下帧GPU=frames[n+1]["GPU"],
                        最近注册或复用行=e["行号"] if e else "",距最近注册或复用秒=round(t-e["安卓秒"],4) if e else None))
if args.history:
    assert all(h["间隔"]>500 for h in hitches)


def stats(group):
    a=sorted(f["间隔"] for f in group)
    return {"计数":len(a),"耗时秒":round(sum(a)/1000,4),"平均帧率":round(1000*len(a)/sum(a),3),
            "中位毫秒":a[(len(a)-1)//2],"P95毫秒":a[math.ceil(len(a)*.95)-1],"最大毫秒":a[-1],
            "大于50毫秒":sum(x>50 for x in a),"每分钟大于50毫秒":round(60000*sum(x>50 for x in a)/sum(a),2),
            "大于500毫秒":sum(x>500 for x in a),"组末峰值MiB":max(f["内存"] for f in group)}


result={"范围":[begin,end],"整段":stats(interval),
        "按阶段":{name:stats([f for f in interval if f["场景"]==name]) for name in sorted(set(f["场景"] for f in interval))},
        "长帧定位":{"帧数":len(hitches),"场景":collections.Counter(h["场景"] for h in hitches)}}
for label in ["主线程","渲染线程","GPU"]:
    result["长帧定位"][label]={"本帧超过500":sum(h[label]>500 for h in hitches),
                               "本帧或下一帧超过500":sum(max(h[label],h["下帧"+label])>500 for h in hitches)}
result["长帧定位"]["最大帧"]=max(hitches,key=lambda h:h["间隔"],default=None)
print(result["整段"])
print(result["长帧定位"])
result.update({"舱段事件":events,"逐帧核对":hitches,
               "时间依据":"上一组写日志的时间约为本组第一个采样点，组内从第 2 帧开始累加。线程时长可能跨帧或由同一读数重复报告。关联不能证明具体 GPU 指令阻塞。"})
(dest/"帧时归因.json").write_text(json.dumps(result,ensure_ascii=False,indent=2), encoding="utf-8")
with (dest/"帧间隔.csv").open("w", encoding="utf-8-sig",newline="") as out:
    w=csv.DictWriter(out,fieldnames=interval[0].keys())
    w.writeheader()
    w.writerows(interval)
