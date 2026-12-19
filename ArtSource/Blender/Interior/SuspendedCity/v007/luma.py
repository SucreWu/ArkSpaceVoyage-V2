"""以无损原图复查单变量差异。像素差只用于定位，不能代替画面判断。"""
import numpy as np,json,hashlib,sys
from pathlib import Path
from PIL import Image
from functools import lru_cache
src=Path(__file__).resolve().parent
ev=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
@lru_cache(maxsize=4)
def pixels(p):return np.asarray(Image.open(p).convert('RGB'),np.int16)
def compare(first,second,crop=None):
    a=pixels(first);b=pixels(second)
    assert a.shape==b.shape
    if crop:
        x,y,r,s=crop
        a=a[y:s,x:r]
        b=b[y:s,x:r]
    lum=lambda x:(x[:,:,0]*.2126+x[:,:,1]*.7152+x[:,:,2]*.0722)
    d=np.abs(a-b)
    g=lum(a);o=lum(b)
    return {'测区':crop or '全图','像素数':int(g.size),'全局颜色均差':round(float(d.mean()),6),'亮度平均绝对差':round(float(abs(g-o).mean()),6),'平均亮度':list(map(lambda v:round(float(v),3),[g.mean(),o.mean()])),'最大单通道差':int(d.max()),'差超8像素':int((d.max(axis=2)>8).sum()),'差超24像素':int((d.max(axis=2)>24).sum())}
def report():
    rects={'A':{'薄沿':[96,75,291,218],'车与天际':[608,219,790,299],'近栏':[762,411,1008,567]},'B':{'浪口':[200,53,367,167],'街心':[344,244,670,399],'树':[793,171,1008,400],'前地':[273,438,832,567]},'H':{'袋与手':[479,230,556,321],'层架与柜':[226,206,360,306],'杯架':[754,247,935,355]},'G':{'店与人':[32,343,230,510]},'C':{'近浪':[14,54,696,486]}}
    out={'来源':sha(src/'SC_Light.blend'),'说明':'同一工作文件，1024×576，Cycles 5 采样。表内先写正常状态，再写变体。亮度为解码显示 RGB 在 0 到 255 的加权和，仅用于同一条件下的数值对照，不是光度计测量。测区是矩形，并非逐物件遮罩。','对照':[]}
    more=['OnlyGlow'] if 'glass'in sys.argv else []
    for item in sorted([p.name for p in ev.glob('Off*')if p.is_dir()])+['Empty','Locked']+more:
        for p in sorted((ev/item).glob('*.png')):
            angle=p.stem.split('-')[0]
            baseline=ev/'Single'/p.name
            if item=='Locked'and p.stem=='A-1':baseline=ev/'Locked/A-238.png'
            if not baseline.exists():raise FileNotFoundError(baseline)
            variant=compare(baseline,p)
            row={'基准':baseline.relative_to(ev).as_posix(),'变化':p.relative_to(ev).as_posix(),'摘要':[sha(baseline),sha(p)],'全图':variant,'局部':{k:compare(baseline,p,v)for k,v in rects.get(angle,{}).items()}}
            out['对照'].append(row)
            if item=='Empty'or p.stem=='A-1':assert variant['最大单通道差']==0
            print(row['变化'],variant['亮度平均绝对差'],variant['差超8像素'],{k:round(v['亮度平均绝对差'],2)for k,v in row['局部'].items()})
    path=ev/('luma.json'if more else 'luma_base.json')
    with path.open('x',encoding='utf8')as f:json.dump(out,f,ensure_ascii=False,indent=2)
if __name__=='__main__':report()