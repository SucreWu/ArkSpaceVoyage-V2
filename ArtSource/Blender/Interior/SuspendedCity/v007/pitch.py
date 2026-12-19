"""比较高台入画范围。由相机实测姿态回算共同区间，竖直画角由宽高比和固定水平画角推导。"""
from pathlib import Path
from math import sin,cos,tan,radians,degrees,atan,atan2,acos,hypot
import hashlib,json
src=Path(__file__).resolve().parent
out=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def load(key):return json.loads((out/(key+'.json')).read_text('utf8'))
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sample():
    walk=load('recall')
    motion=load('audit')['逐帧']
    assert walk['摘要']==hashfile(src/'SC_Recall.blend')
    assert walk['输入']==hashfile(src/'SC_Light.blend')
    span=tan(radians(44))
    rows=[]
    peak=0
    for row,frame in zip(walk['实测'],motion):
        i=row['帧']
        assert i==frame['帧']
        x,y,z=row['实际光心']
        az,tilt=map(radians,row['方位及仰角'])
        pts={'出餐点':[-14.18,16.24,1.23],'第二车窗':[55.165,84.77+frame['列车位移米'],29.41],'树冠内点':[12,25,10.2]}
        refs={}
        for key,p in pts.items():
            vx,vy,vz=p[0]-x,p[1]-y,p[2]-z
            fwd=vx*sin(az)+vy*cos(az)
            side=vx*cos(az)-vy*sin(az)
            depth=fwd*cos(tilt)+vz*sin(tilt)
            v=(vz*cos(tilt)-fwd*sin(tilt))/depth/span/2
            u=.5+side/depth/span/2
            ref=row['地标取样'][key]
            screen=[u,.5-v*16/9]
            fit=(depth>0 and all(0<=t<=1 for t in screen))
            if fit:
                gap=max(abs(t-a)for t,a in zip(ref['屏幕比例'],screen))
                peak=max(peak,gap)
            assert fit==ref['入画']
            refs[key]=dict(竖直中心角=degrees(atan2(vz,fwd)),横向比=abs(side)/(span*hypot(fwd,vz)),标准=screen,宽屏=[u,.5-v*20/9],在前=depth>0)
        def interval(ratio,pad):
            half=degrees(atan(span/ratio*(1-2*pad)))
            low,high=-90,90
            for v in refs.values():
                ratio_x=v['横向比']/(1-2*pad)
                if ratio_x>=1:return None
                radians_ok=min(half,degrees(acos(ratio_x)))
                low=max(low,v['竖直中心角']-radians_ok)
                high=min(high,v['竖直中心角']+radians_ok)
            return [low,high]if low<=high else None
        def all_visible(size):
            return all(v['在前'] and all(0<=u<=1 for u in v[size])for v in refs.values())
        rows.append(dict(帧=i,原机位=row['机位'],沿栏位置米=hypot(x+25,y-4),眼朝向度=row['方位及仰角'],地标=refs,标准同框=all_visible('标准'),宽屏同框=all_visible('宽屏'),标准俯仰可行角=interval(16/9,0),宽屏俯仰可行角=interval(20/9,0),标准各边内收5个百分点=interval(16/9,.05),宽屏各边内收5个百分点=interval(20/9,.05)))
    assert len(rows)==288 and peak<.00001
    outobj=dict(方法='使用 SC_Recall 的实际机位。每帧固定眼位、偏航、物件与水平视场，仅求三处参考点都在画内的俯仰角交集。标准与宽屏的竖直画角不同。用原始逐帧投影复核标准画幅，再用相同模型计算宽屏。',口径='出餐点是世界固定点，不跟随被取走的纸袋。第二车窗取运动中的窗带内点。树冠取冠内 (12,25,10.2)。同框只测参考点，忽略前后遮挡与物件轮廓。内收 5% 是额外对照，不作验收标准。',原始摘要=hashfile(out/'recall.json'),标准与实测最大画幅偏差=peak,竖直视场度={k:2*degrees(atan(span/r))for k,r in [('标准',16/9),('宽屏',20/9)]},标准三点都入画的帧=[r['帧']for r in rows if r['标准同框']],宽屏三点都入画的帧=[r['帧']for r in rows if r['宽屏同框']],逐帧=rows)
    print('三个点同时入画',outobj['标准三点都入画的帧'],outobj['宽屏三点都入画的帧'])
    for i in [36,52,166,225]:
        r=rows[i-1]
        print(i,r['标准俯仰可行角'],r['宽屏俯仰可行角'],r['标准各边内收5个百分点'])
    with (out/'pitch.json').open('x',encoding='utf8')as f:json.dump(outobj,f,ensure_ascii=False,indent=2)
if __name__=='__main__':sample()
