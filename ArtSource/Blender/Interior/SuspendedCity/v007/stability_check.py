"""比较原片中变化最大的相邻两帧。将帧间差与同帧复拍差分开记录。"""
from film import *
def run():
    q=read(ev/'sampling.json')
    full=read(ev/'Ascent.json')
    assert full['差值最高的五帧'][0][0]==63
    assert q['母版']==full['输入']['母版摘要']
    for r in q['检查']:
        assert r['原图']==digest(ev/'Ascent'/('%04d.png'%r['帧']))
        assert r['复拍']==digest(ev/'Sampling'/r['文件'])
    def img(n,kind):
        path=ev/('Ascent'if not kind else 'Sampling')/((kind+'_' if kind else '')+'%04d.png'%n)
        return np.asarray(Image.open(path).convert('L'),dtype=np.int16)
    def measure(a,b):
        t=np.abs(a-b)
        score=lambda v:round(float(v.mean()),5)
        return dict(全幅=score(t),上半部=score(t[:360]),下半部=score(t[360:]),差超过18像素=int((t>18).sum()),超过8像素占比=round(float((t>8).mean()),6))
    check={str(n):measure(img(n,''),img(n,'Repeat'))for n in (62,63)}
    grid={tag:[measure(img(n,kind),img(n-1,kind))for n in (62,63,64)]for tag,kind in [('原版',''),('开关对拍','Toggle')]}
    assert grid['原版'][1]['全幅']==full['差值最高的五帧'][0][1]
    record=dict(说明='显示亮度 0 至 255 逐像素绝对差的平均值。固定 A，无损 PNG。三列为 61 与 62、62 与 63、63 与 64 帧。只改变复拍线程数并核对重复性，再切换灯光树。局部比较只支持定位问题，不能推断整条成片或引擎表现。',原图灯光树=q['初始灯光树'],原图中位相邻差=full['相邻均差分位'][1],同设置两次复拍=check,相邻帧=grid,复拍摘要=digest(ev/'sampling.json'))
    with (ev/'stability.json').open('x',encoding='utf8')as f:json.dump(record,f,ensure_ascii=False,indent=2)
    print('同条件复拍',check,'帧间差',grid)
if __name__=='__main__':run()
