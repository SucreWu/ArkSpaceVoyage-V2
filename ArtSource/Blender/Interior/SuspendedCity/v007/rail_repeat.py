"""对比同一次先拍高台后拍 H 与单独从 H 开始。记录同帧灰度和跨帧变化，不把两者混为一谈。"""
from pathlib import Path
from PIL import Image
import json,hashlib
import numpy as np
src=Path(__file__).resolve().parent
ev=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def measure(left,right):
    d=np.abs(left-right)
    y,x=np.unravel_index(np.argmax(d),d.shape)
    return dict(均差=round(float(d.mean()),8),等值像素=int((d==0).sum()),超过8=int((d>8).sum()),超过24=int((d>24).sum()),最大值=int(d[y,x]),最大位置=[int(x),int(y)]if d[y,x]else None)
def run():
    ref=read(ev/'RailLight.json')
    test=read(ev/'RailFirst.json')
    for label in ('来源','脚本','改动','灯光树'):assert ref[label]==test[label]
    assert ref['来源']==sha(src/'SC_Light.blend') and ref['脚本']==sha(src/'distribution.py')
    assert [(i['镜头'],i['帧'])for i in ref['帧']]==[('A',62),('A',63),('H',62),('H',63)]
    assert [(i['镜头'],i['帧'])for i in test['帧']]==[('H',62),('H',63)]
    assert all(x['采样']==6 for x in ref['帧'][-2:]+test['帧'])
    for case in (ref,test):
        for r in case['帧']:assert sha(ev/r['文件'])==r['摘要']
    seq=read(ev/'TrackH/sequence.json')
    assert seq['母版摘要']==sha(src/'SC_RailLight.blend')and seq['机位']=='H'and seq['采样']==6
    records={}
    timeline={}
    for tag,prefix in [('HandOver',''),('RailLight','H_'),('RailFirst','H_'),('TrackH','')]:
        series=[]
        paths=[ev/tag/(prefix+'%04d.png'%k)for k in [62,63]]
        for p in paths:
            sample=np.asarray(Image.open(p).convert('L'),np.int16)
            assert sample.shape==(540,960)
            series.append(sample)
        records[tag]=dict(摘要=[sha(p)for p in paths],相邻差=measure(*series))
        timeline[tag]=series
    effects={}
    for orig,dst in [('RailLight','TrackH'),('RailLight','RailFirst'),('RailFirst','TrackH')]:
        events={}
        for i,f in enumerate([62,63]):events[str(f)]=measure(timeline[orig][i],timeline[dst][i])
        effects[orig+'_'+dst]=events
        print(orig,dst,[(val['均差'],val['最大值'])for val in events.values()],flush=True)
    output=dict(取值='第 62、63 帧，8 位显示灰度，960 × 540，6 个样本，曝光与种子不变。比较完整图片，不只比较柜台。',初拍=sha(ev/'RailLight.json'),独立=sha(ev/'RailFirst.json'),长片=sha(ev/'TrackH/sequence.json'),顺序='RailLight 使用 SC_Light，先 A 两帧，再 H 两帧。RailFirst 用同一脚本直接拍 H。两组打开持久数据，7 个线程。TrackH 是 SC_RailLight 的 H 连续复片，9 个线程。HandOver 是保留原材质抽样的 H 初片。',限制='同帧差异和前后帧跳动是独立问题。此表不能定位 Cycles 内部缓存、光路、去噪与采样序列的具体实现。',相邻帧=records,同帧=effects)
    target=ev/'rail_repeat.json'
    if target.exists():assert read(target)==output
    else:
        with target.open('x',encoding='utf8')as out:json.dump(output,out,ensure_ascii=False,indent=2)
if __name__=='__main__':run()
