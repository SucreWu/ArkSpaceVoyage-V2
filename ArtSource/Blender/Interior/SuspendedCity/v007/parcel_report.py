"""逐帧复核袋体像素段，分别报告袋心被挡、整袋被挡和出画。"""
from pathlib import Path
from collections import Counter
from itertools import groupby
import json,hashlib
SRC=Path(__file__).resolve().parent
EV=SRC.parents[4]/'Saved/Cabin/SuspendedCity'/SRC.name
def read(name):return json.loads((EV/(name+'.json')).read_text('utf8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def spans(numbers):
    groups=[]
    for _,group in groupby(enumerate(numbers),lambda pair:pair[1]-pair[0]):
        ids=[v for _,v in group]
        groups.append([ids[0],ids[-1]])
    return groups
def scan(q,w,h):
    box=q['投影范围']
    values=Counter()
    prev=-1
    for y,r in q['行段']:
        assert 0<=y<h and box[1]<=y<box[3] and prev<y
        prev=y
        edge=0
        for a,b,i in r:
            assert edge<=a<b<=w and 1<=i<=7 and box[0]<=a<b<=box[2]
            edge=b
            values[i]+=b-a
    total=sum(values.values())
    assert total==q['单独入画'] and values[1]==q['实际可见']
    assert 0<=q['隔玻璃']<=values[1]
    assert (round(values[1]/total,7)if total else None)==q['占比']
    assert sum(v for k,v in q['遮挡物'])==total-values[1]
    return [values[k] for k in range(1,8)]
def run():
    q=read('BagWalk')
    plan=read('arrival')
    demo=read('ParcelTrial')
    assert q['来源']==plan['摘要']==sha(SRC/'SC_Arrival.blend')
    assert q['实走']==sha(EV/'arrival.json')
    assert q['脚本']==sha(SRC/'parcel.py')==demo['脚本']
    assert q['尺寸']==[1280,720]and len(q['逐帧'])==288
    controls=[]
    for probe in demo['逐帧']:
        assert probe==q['逐帧'][probe['帧']-1]
        controls.append(probe['帧'])
    assert q['复核']['G']==demo['复核']['G']
    ref=scan(q['复核']['G'],1920,1080)
    visible=[]
    central=[]
    marginal=[]
    blocked=[]
    outside=[]
    marks=[]
    cut=[]
    for f,(a,p)in enumerate(zip(q['逐帧'],plan['实测']),start=1):
        assert a['帧']==p['帧']==f and a['袋心首面']==p['袋心首面']
        counts=scan(a,1280,720)
        if a['单独入画']==0:
            outside.append(f)
            kind='无袋面入画'
        elif counts[0]==0:
            blocked.append(f)
            kind='整袋被挡'
        else:
            visible.append(f)
            kind='仍有袋面可见'
        first=p['袋心首面']
        if p['袋心入画']and first!='直达'and not first.startswith('Bag_'):
            central.append(f)
            if counts[0]:marginal.append(f)
        if not p['袋心入画']and counts[0]:cut.append(f)
        marks.append(dict(帧=f,站位=p['机位'],首面=first,判定=kind,类别计数=counts,入画量=a['单独入画'],可见比例=a['占比'],首层玻璃=a['隔玻璃']))
    assert spans(central)==[[101,184]]
    summary=dict(复核依据=sha(EV/'BagWalk.json'),独立小样=sha(EV/'ParcelTrial.json'),小样核对一致帧=controls,相机='实走帧与 SC_Arrival 逐帧矩阵一致，1280 × 720。单样本。',高分辨率对照G=ref,类别=q['分类'][1:],逐帧=marks)
    dims={'袋心被挡':central,'袋心被挡仍有袋面':marginal,'整袋被挡':blocked,'仍有袋面可见':visible,'无袋面入画':outside,'袋心出画仍有袋面':cut}
    assert len(visible)+len(blocked)+len(outside)==288
    for key,items in dims.items():
        summary[key]=dict(帧段=spans(items),帧数=len(items),秒=round(len(items)/24,6))
        print(key,summary[key],flush=True)
    summary['说明']='所有帧段含首尾。袋心被挡与袋体三个状态各自统计。整袋被挡只计本来有袋面入画但被前方其他实体完全盖住的帧。无袋面入画包括在画外或投影无任何像素中心命中。局部出画时分母只计画幅里的投影。手部颜色表示对应手臂组件，包括袖、掌、手指及随身部件。'
    path=EV/'bag_report.json'
    if path.exists():assert read('bag_report')==summary
    else:
        with path.open('x',encoding='utf8')as f:json.dump(summary,f,ensure_ascii=False,indent=2)
if __name__=='__main__':run()
