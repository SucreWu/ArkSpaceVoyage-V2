"""从 Insights 事件中回读长帧对应的线程栈。只保留大于阈值的范围、原始计时器编号和时间。"""
import csv
import json
import math
from pathlib import Path
import sys

path=Path(sys.argv[1])
threshold=float(sys.argv[2]) if len(sys.argv)>2 else .3
def read(name):
    with (path/(name+".csv")).open(encoding="utf-8-sig") as file:
        return {r["Id"]: r for r in csv.DictReader(file)}
threads=read("threads")
timers=read("timers")
out=[]
counts={}
with (path/"events.csv").open(encoding="utf-8-sig") as file:
    fields=file.readline().strip().split(",")
    assert fields==["ThreadId","TimerId","StartTime","EndTime","Depth"]
    for n,line in enumerate(file,2):
        th,key,a,b,depth=line.rstrip().split(",")
        span=float(b)-float(a)
        counts[th]=counts.get(th,0)+1
        if not math.isfinite(span) or span<threshold:
            continue
        timer=timers[key]
        out.append({"行":n,"线程":threads[th]["Name"],"事件":timer["Name"],"深度":int(depth),"开始":float(a),
                    "结束":float(b),"毫秒":round(span*1000,3),"源":timer["File"],"源码行":timer["Line"]})
out.sort(key=lambda x:(x["开始"],x["线程"],x["深度"]))
(path/"长事件.json").write_text(json.dumps({"总事件":sum(counts.values()),"时长下限":threshold,
    "线程":{threads[t]["Name"]:n for t,n in counts.items()},"长事件":out},ensure_ascii=False,indent=2),encoding="utf-8")
print(sum(counts.values()),len(out))
for r in out:
    if r["开始"]>30 and r["毫秒"]>500 and (r["线程"]=="RHIThread" or r["深度"]>=12 or r["事件"]=="Frame Sync Time"):
        print(r["线程"],r["开始"],r["毫秒"],r["深度"],r["事件"][:75])
