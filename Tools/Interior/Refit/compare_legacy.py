"""将阶段 00 的 7B 补拍与样板版默认入口的 26 个镜头逐个匹配。"""
import argparse
from pathlib import Path
import hashlib
import math
import json
from PIL import Image
import numpy as np

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('before',type=Path)
p.add_argument('after',type=Path)
pair=p.parse_args()
def read(folder):
    return json.loads((folder/"result.json").read_text("utf8"))
a,b=read(pair.before),read(pair.after)
assert a["passed"] and b["passed"] and a["checks"]==b["checks"]
assert set(a["positions"])==set(b["positions"]) and len(b["positions"])==26
rows=[]
for key,pose in a['positions'].items():
    snap=next(pair.before.glob(key+"*png"))
    after=pair.after/snap.name
    delta=math.dist(pose,b["positions"][key])*1000.
    assert delta<1.0,(key,delta)
    source,target=(np.asarray(Image.open(path).convert("RGB"),dtype=np.int16) for path in [snap,after])
    assert target.shape==source.shape==(720,1280,3)
    diff=np.abs(target-source)
    count=int((diff.max(axis=-1)>8).sum())
    kind="样板涉及" if key[:3] in ("20_","21_") else "母港" if key[:3] in ("00_","17_") else "舱内回归"
    if kind=="舱内回归":
        assert count==0,key
    if kind=="样板涉及":
        assert count>0,key
    rows.append({"机位":key,"类别":kind,"原图":snap.name,"光心差毫米":round(delta,3),
                 "最大通道差":int(diff.max()),"通道差大于8的像素数":count,"平均通道差":round(float(diff.mean()),4),
                 "原图哈希":hashlib.sha256(snap.read_bytes()).hexdigest(),"新图哈希":hashlib.sha256(after.read_bytes()).hexdigest()})
data={"检查":len(b["checks"]),"机位":len(rows),"最大光心差毫米":max(e["光心差毫米"] for e in rows),
      "舱内回归数":sum(r["类别"]=="舱内回归" for r in rows),
      "舱内最大通道差":max(r["最大通道差"] for r in rows if r["类别"]=="舱内回归"),
      "母港超阈值像素数":[r["通道差大于8的像素数"] for r in rows if r["类别"]=="母港"],
      "对照":rows}
(pair.after/"旧入口回归.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
print({k:v for k,v in data.items() if k!="对照"})
