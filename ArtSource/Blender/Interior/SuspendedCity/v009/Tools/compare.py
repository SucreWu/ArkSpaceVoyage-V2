"""核对两种画幅和同位置开关在移动预览下是否有可见影响。变化量不表达美术质量或手机性能。"""
from pathlib import Path
from PIL import Image,ImageChops
import json,sys

root=Path(sys.argv[1])
def img(name,where='Fixed'):
    with Image.open(root/where/(name+'.png')) as picture:
        assert picture.size==(1920,1080 if where!='Wide' else 864)
        return picture.convert('RGB')

def diff(a,b):
    d=ImageChops.difference(a,b)
    band=d.convert('L')
    hist=band.histogram()
    return dict(over8=sum(hist[9:]),mean=round(sum(k*v for k,v in enumerate(hist))/sum(hist),4),
        area=band.point(lambda x:255 if x>8 else 0).getbbox())

pairs={}
for q in sorted((root/'Fixed').glob('*.png')):
    parts=q.stem.split('_')
    if len(parts)==3:
        base=parts[0] if parts[1]=='52' else '_'.join(parts[:2])
        pairs[q.stem]=dict(base=base,**diff(img(base),img(q.stem)))
if (root/'Bound'/'Water_180_Wave.png').exists():
    pairs['C_160_Wave']['note']='早期组合冻结了所有 Drift 时钟，不能单独判断水面。以下 Bound 仅冻结水体。'
    for key in ('C_160','Water_180'):
        pairs['Bound/'+key+'_Wave']=dict(base='Bound/'+key,**diff(img(key,'Bound'),img(key+'_Wave','Bound')))
    for key in ('A','B','H'):
        pairs['Bound/'+key]=dict(base='Fixed/'+key,note='仅核对动态包围盒补齐前后的同位画面',**diff(img(key),img(key,'Bound')))
wide={}
for name in ['A','B','G','H','F','F1','C','J_280']:
    a=img(name)
    wide[name]=diff(a.crop((0,108,1920,972)),img(name,'Wide'))
print('单项及组合对比',[(k,v['over8']) for k,v in pairs.items()])
print('宽屏中央相同区域的亮度绝对差均值',[(k,v['mean']) for k,v in wide.items()])
stats=dict(method='同分辨率下 RGB 绝对差按亮度加权，over8 为大于 8/255 的像素数，area 为其外接框。宽屏另将 1920×1080 中心上下各扣 108 行作几何对照，交付仍为两组原始像素。阴影级联和抗锯齿可产生差异。不可据此判定美术或帧率。',switches=pairs,wide=wide)
(root/'switches.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
