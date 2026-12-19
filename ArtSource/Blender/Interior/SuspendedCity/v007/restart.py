"""核对高台实走第 254、255 帧在重启前后的连续性。独立复拍跨过断点的两帧，保留原图。"""
from pathlib import Path
import hashlib,json
import numpy as np
from PIL import Image
SRC=Path(__file__).resolve().parent
EV=SRC.parents[4]/'Saved/Cabin/SuspendedCity'/SRC.name
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):
    return json.loads(path.read_text('utf8'))
def rgb(path):
    with Image.open(path) as img:
        assert img.mode=='RGB'and img.size==(1600,900)
        return np.asarray(img,dtype=np.int16)
def audit():
    main=EV/'LookBack'
    run=EV/'EdgeCheck'
    meta=read(main/'sequence.json')
    control=read(run/'sequence.json')
    assert meta['预期区间']==[1,288]and control=={**meta,'预期区间':[254,255]}
    assert meta['母版摘要']==sha(SRC/'SC_Recall.blend')
    assert meta['路径摘要']==sha(EV/'recall.json')and meta['采样']==10
    def index(folder):
        return [json.loads(line)for line in (folder/'timings.jsonl').read_text('utf8').splitlines()if line.strip()]
    frames=index(main)
    replay=index(run)
    assert [a['帧']for a in frames]==list(range(1,len(frames)+1)) and len(frames)>=257
    assert [a['帧']for a in replay]==[254,255]
    prefix=hashlib.sha256()
    for row in frames[:257]:
        file=main/('%04d.png'%row['帧'])
        assert row['SHA256']==sha(file) and row['字节']==file.stat().st_size
        if row['帧']<=254:prefix.update(bytes.fromhex(row['SHA256']))
    pairs=[]
    for row in replay:
        t=row['帧']
        f='%04d.png'%t
        assert sha(run/f)==row['SHA256']
        diff=np.abs(rgb(main/f)-rgb(run/f))
        pairs.append(dict(帧=t,原序列=sha(main/f),跨断点独立复拍=sha(run/f),不同像素=int(np.count_nonzero(np.any(diff>0,axis=2))),最大通道差=int(diff.max()),通道绝对差均值=float(diff.mean())))
    neighbors=[]
    for i in range(253,258):
        a=rgb(main/('%04d.png'%(i-1)))
        b=rgb(main/('%04d.png'%i))
        neighbors.append(dict(帧=i,相邻帧通道绝对差均值=float(np.abs(a-b).mean())))
    out=dict(序列参数=sha(main/'sequence.json'),复拍参数=sha(run/'sequence.json'),复拍时间记录=sha(run/'timings.jsonl'),脚本=sha(Path(__file__)),渲染脚本=sha(SRC/'track.py'),前254帧摘要串联复算=prefix.hexdigest(),原图截至=254,续算始于=255,验证说明='原进程在第 255 帧写盘前停止。先逐张核对 1 至 254 帧的字节数、序号和 SHA256。按同一母版与路径续算仅缺的帧，再启动独立进程从 254 连续拍到 255，不重写原件。两组图同为 1600 × 900、10 采样。逐像素比较以解码后的 RGB 为准，文件头中的时刻等元数据可能不同。',同帧=pairs,附近原始帧=neighbors)
    target=EV/'restart.json'
    if target.exists():assert read(target)==out
    else:
        with target.open('x',encoding='utf8')as f:json.dump(out,f,ensure_ascii=False,indent=2)
    print('复拍同帧差异像素',[v['不同像素']for v in pairs],'前后相邻帧均差',[round(v['相邻帧通道绝对差均值'],3)for v in neighbors])
if __name__=='__main__':audit()
