"""基于原图与求值三角面投影比较材质。矩形测区和遮挡投影分别列出。"""
from elements import *
from PIL import Image
from functools import lru_cache
prior=EV.parent/'v007'
def stats(q):
    p25,mid,p75=np.percentile(q,[25,50,75])
    return dict(像素=q.size,平均=round(float(q.mean()),3),中间一半范围=[round(float(p25),3),round(float(p75),3)],中位=round(float(mid),3))
@lru_cache(maxsize=4)
def luminance(path):
    with Image.open(path)as f:return np.asarray(f.convert('L'),np.float32)
def block(xy,view):
    a,b,u,v=xy
    return view[b:v,a:u]
def delta(name,paths,rect):
    a=luminance(paths[0])
    view=block(rect,a)
    rows=[]
    for p in paths:
        b=luminance(p)
        assert b.shape==a.shape
        crop=block(rect,b)
        rows.append(dict(图像=p.relative_to(EV.parent).as_posix(),摘要=sha(p),亮度=stats(crop),与首图平均绝对差=round(float(np.abs(crop-view).mean()),4)))
    return dict(项目=name,左上及右下=rect,明细=rows)
def choose(name,k):return EV/name/(k+'.png')
def same_camera():
    stage=read(EV/'surface_study.json')
    extra=read(EV/'surface_extra.json')
    for k in ['母版','初始回读','适配脚本','替换实例']:assert stage[k]==extra[k]
    for a,b in zip(stage['阶段'],extra['阶段']):
        assert a['本步变化']==b['本步变化'] and a['受影响实例']==b['受影响实例']
    stage['阶段']+=extra['阶段']
    opened=read(EV/'context.json')
    noglass=read(EV/'no_glass.json')
    assert stage['母版']==opened['来源']==noglass['来源']==sha(PREV)
    assert opened['重组']==stage['初始回读']==sha(SRC/'SC_Exchange.blend')==noglass['重组']
    assert stage['适配脚本']==sha(SRC/'adapt.py')
    assert opened['替换实例']==stage['替换实例']==noglass['替换实例']
    shots=opened['画面']+noglass['画面']
    for r in shots:
        assert r['时刻']==52 and sha(EV/r['文件'])==r['摘要']
        assert r['脚本']==sha(SRC/'context.py')
    for phase in stage['阶段']:
        for r in phase['复拍']:
            assert r['帧']==52 and sha(EV/r['文件'])==r['文件摘要']
            assert r['脚本']==sha(SRC/'tune.py') and r['材质']==stage['适配脚本']
    return [len(shots),sum(len(z['复拍'])for z in stage['阶段'])]
def inspect():
    counts=same_camera()
    data=read(EV/'framing_check.json')
    groups=[('树冠',[4,21]),('树梢',[21]),('深海主体',[11]),('薄沿',[12]),('车体下部',[8,9]),('承托与扶手',[6]),('纸袋',[13]),('手',[14,15,16]),('住宅',[19])]
    checks={}
    branches={'A':['Rebuilt','Coat','Backlit','Ready'],'B':['Rebuilt','Coat','Backlit','Ready'],'G':['Rebuilt','Coat','Backlit','Ready'],'D':['Rebuilt','Ready'],'H':['Rebuilt','Coat','Ready'],'J':['Rebuilt','Coat','Ready'],'F':['Rebuilt','Ready'],'C':['Rebuilt','Ready'],'E':['Rebuilt','Ready']}
    for name in ['A','B','G','D','H','J','F','C','AWide','BWide','GWide']:
        wide=name.endswith('Wide')
        k=name[0]
        a=(prior/('Wide' if wide else 'Fixed')/(k+'.png'))
        paths=[a]+[choose(kind,k)for kind in (['Wide','ReadyWide']if wide else branches[k])]
        info={'文件':[p.relative_to(EV.parent).as_posix()for p in paths],'摘要':[sha(p)for p in paths],'区域':{}}
        maps=[]
        for family in ['Source','Exchange']:
            p=choose('Framing_Check',family+'_'+name)
            assert sha(p)==data[family][name]['文件摘要']
            with Image.open(p)as f:
                assert f.mode=='P'and f.size==((2400 if wide else 1920),1080)
                maps.append(np.asarray(f))
        levels=[luminance(p)for p in paths]
        for scope,index in groups:
            g0,g1=[np.isin(m,index)for m in maps]
            both=g0&g1
            if not np.any(both):continue
            joined=g0|g1
            info['区域'][scope]={'精模可见':int(g0.sum()),'回读可见':int(g1.sum()),'共有':int(both.sum()),'交并比':round(float(both.sum()/joined.sum()),6),'共区亮度':[stats(q[both])for q in levels],'与精模共区平均绝对差':[round(float(abs(q[both]-levels[0][both]).mean()),3)for q in levels[1:]]}
        checks[name]=info
    regions=[]
    for k,rect in [('H',[440,379,660,553]),('G',[18,701,180,790]),('J',[1500,284,1807,896])]:
        regions.append(delta(k+' 玻璃区域',[prior/'Fixed'/(k+'.png')]+[choose(n,k)for n in ['Rebuilt','Coat','Ready']],rect))
    for k,rect in [('H',[216,200,381,301]),('G',[0,360,90,438])]:
        row=delta(k+' 关闭亭玻璃',[choose(n,k)for n in ['Glass','NoGlass']],rect)
        assert row['明细'][1]['与首图平均绝对差']>0
        regions.append(row)
    index=read(EV/'angle.json')
    first=index['三手中最小露出面积最多的站位']
    assert first=='G'
    result=dict(生成环境='同一 v007 光照母版，Windows + Blender Cycles CPU。第 52 帧，曝光 −0.31，白平衡 6500 K，固定矩阵与水平视场 88°。',口径='共有区域是同一像素在精模和回读件的分类投影均命中指定类别的集合。叶片按未缩小遮罩取样。玻璃与实体分列，分类结果没有叠加光学折射。亮度按 Pillow 转换到 0 至 255 的显示值，非线性，仅辅助定位。交并比与亮度均不构成通过判定。矩形不排除相邻物件。',画面数原始加无玻璃及分步=counts,投影分组=checks,矩形对照=regions)
    rec(EV/'contrast.json',result)
    for k,key in [('B','树冠'),('G','纸袋'),('A','树梢'),('A','薄沿'),('B','薄沿'),('G','手')]:
        r=checks[k]['区域'][key]
        print(k,key,r['交并比'],[i['平均']for i in r['共区亮度']],r['与精模共区平均绝对差'])
    for r in regions:print(r['项目'],[i['亮度']['平均']for i in r['明细']])
if __name__=='__main__':inspect()