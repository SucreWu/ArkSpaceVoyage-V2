"""每帧复核列车材质直采的前后效果。相邻帧与同帧的亮度读数各自列出。"""
from film import *
import statistics
def check(label,baseline,retest):
    src_a=read(ev/(baseline+'.json'))
    src_b=read(ev/(retest+'.json'))
    proof=read(ev/'rail_fix.json')
    assert src_a['输入']['母版摘要']==proof['原版']and src_b['输入']['母版摘要']==proof['另存']
    for key,value in src_a['输入'].items():
        if key not in ('来源','母版摘要'):assert value==src_b['输入'][key],key
    assert src_a['输入']['机位']==src_b['输入']['机位']==label
    n=src_a['逐帧摘要通过']
    assert n==src_b['逐帧摘要通过']
    def chart(q):
        pairs=q['差值']
        assert [a[0]for a in pairs]==list(range(2,n+1))
        peak=max(pairs,key=lambda a:a[1])
        return dict(帧数=n,相邻均差=[a[1]for a in pairs],最高帧=peak[0],峰值=peak[1],中位数=round(statistics.median(a[1]for a in pairs),6),原峰位置=pairs[61][1],最大五处=q['差值最高的五帧'])
    original=chart(src_a)
    revised=chart(src_b)
    assert original['最高帧']==63
    changes=[]
    repeat={}
    def img(p):return np.asarray(Image.open(p).convert('L'),dtype=np.int16)
    for t in range(1,n+1):
        a=ev/baseline/('%04d.png'%t)
        b=ev/retest/a.name
        im=img(b)
        delta=np.abs(im-img(a))
        changes.append([t,round(float(delta.mean()),6),int(np.sum(delta>18))])
        if t in (62,63):
            r=img(ev/'RailLight'/(label+'_'+a.name))
            repeat[str(t)]=dict(同一采样参数下像素差平均=round(float(abs(im-r).mean()),6),最大差=int(abs(im-r).max()))
    print(label,'跳变',original['原峰位置'],revised['原峰位置'],'全片峰值及位置',revised['峰值'],revised['最高帧'],'复拍',repeat,flush=True)
    return dict(原片=original,复片=revised,同帧差=changes,定点对照=repeat,摘要=[digest(ev/(name+'.json'))for name in (baseline,retest)])
if __name__=='__main__':
    q=dict(条件='SC_Light 与 SC_RailLight。二者相差一个未启用的近检相机，以及列车三种发光材质的直接采样设置。固定相机、同一帧号、像素数、样本数、随机种子和曝光。渲染线程数从 17 调为 9，另用 7 线程复拍第 62 与 63 帧交叉检查。相邻均差从第 2 帧开始，数值表示本帧对上帧原始 PNG 的 8 位显示亮度绝对差均值。定点对照引用早期 RailLight 复拍。该组从 A 直接切换到 H，保留持久数据，H 同帧不能作为独立复拍的基准。另见 sample_result.json 中独立进程的 RailFirst 及关闭持久数据的 RailCold。',同帧口径='每行依次为帧号、两版之间的亮度平均绝对差、差值大于 18 的像素数。运动、遮挡、反射、去噪都会改变统计量。无阈值代替目视。',A=check('A','Ascent','TrackA'),H=check('H','HandOver','TrackH'))
    with (ev/'track_delta.json').open('x',encoding='utf8')as f:json.dump(q,f,ensure_ascii=False,indent=2)
