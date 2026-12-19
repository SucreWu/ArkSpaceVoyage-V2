"""按实际帧号核对高台投影、独立小样和 PNG。实走片未完成时可先核对几何记录。"""
from elements import *
from inventory import fixed
from PIL import Image
source=EV.parent/'v007'
modes=('标准','宽屏')
names=('出餐点','树冠内点','第二车窗')
totals=('三点入画','三处可见','纸袋叶窗','台面叶车')
def at(row,mode):
    return [[v[key]for key in ('可见','单独入画','隔栏板玻璃')]for v in row[mode].values()]
def proof():
    live=read(EV/'DeckTrace.json')
    trial=read(EV/'DeckTest.json')
    rec0=read(source/'recall.json')
    pitch=read(source/'pitch.json')
    assert live['来源']==trial['来源']==rec0['摘要']==sha(SRC.parent/'v007/SC_Recall.blend')
    assert live['核对']==trial['核对']
    for n,x in live['核对'].items():
        assert x==sha((source if n.endswith('.json')else SRC)/n),n
    assert len(live['逐帧'])==288 and live['最大画内坐标差']<.00001
    assert list(live['判读分组'])==['交接台面','主树叶片','第二节窗带','纸袋','列车全体']
    assert [r['帧']for r in trial['逐帧']]==[1,35,36,52,75,76,166,225]
    for item in trial['逐帧']:
        assert item==live['逐帧'][item['帧']-1],item['帧']
        assert sha(EV/'DeckTest'/('%04d.png'%item['帧']))==item['画面摘要']
    summary={}
    actual=live['逐帧']
    moments=[]
    for i,(row,plot,pose)in enumerate(zip(actual,pitch['逐帧'],rec0['实测']),start=1):
        assert row['帧']==plot['帧']==pose['帧']==i
        f=EV/'DeckTrace'/('%04d.png'%i)
        assert sha(f)==row['画面摘要']
        image=np.asarray(Image.open(f))
        assert image.shape==(900,1600)
        test=row.get('宽屏独立摘要')
        if test:
            w=EV/'DeckTrace'/('%04dw.png'%i)
            assert sha(w)==test
            wide=np.asarray(Image.open(w))
            assert wide.shape==(720,1600)
        else:wide=image[90:810]
        for j,mode in enumerate(modes):
            stats=np.bincount((wide if j else image).ravel(),minlength=27)
            for k,r in row[mode].items():
                assert r['可见']==sum(int(stats[t])for t in live['判读分组'][k])
                assert 0<=r['隔栏板玻璃']<=r['可见']<=r['单独入画']
            points=row['画幅投影'][mode]
            assert plot[mode+'同框']==all(v is not None for v in points.values())
            for name in names:
                p=points[name]
                if p is not None:assert max(abs(a-b)for a,b in zip(p,plot['地标'][name][mode]))<1.e-5
        moments.append(dict(station=pose['机位'],tilt=pose['方位及仰角'][1],at=plot['沿栏位置米'],area=[at(row,m)for m in modes],p=[[row['画幅投影'][m][k]for k in names]for m in modes],separate=bool(test)))
    for j,mode in enumerate(modes):
        calculate=lambda pick:[k+1 for k,q in enumerate(moments)if pick(q)]
        reported=live['汇总'][mode]
        rows={'三点入画':calculate(lambda v:all(p is not None for p in v['p'][j]))}
        for n,ids in [('三处可见',[0,1,2]),('纸袋叶窗',[3,1,2]),('台面叶车',[0,1,4])]:
            rows[n]=calculate(lambda v:all(v['area'][j][z][0]for z in ids))
        for n in totals:
            assert len(rows[n])==reported[n]['帧数']
            indices=[f for a,b in reported[n]['帧段']for f in range(a,b+1)]
            assert rows[n]==indices
        summary[mode]=rows
        print(mode,{k:len(v)for k,v in rows.items()},flush=True)
    table=dict(几何=sha(EV/'DeckTrace.json'),小样=sha(EV/'DeckTest.json'),小样逐帧相符=[v['帧']for v in trial['逐帧']],第52帧独立检查=actual[51]['同源复查'],裁切差合计=live['裁切差合计'],逐帧复查数=288,同时入画帧号=summary,关键帧={str(k):moments[k-1]['area']for k in [1,35,36,37,52,74,75,76,104,166,225,285]},顺序='每帧依次为标准、宽屏，各自依次为交接台面、主树叶片、第二节窗带、纸袋、列车全体，各列为可见量、无遮挡时的投影量和穿过栏板的可见量。')
    fixed(EV/'deck_read.json',table)
    return dict(frames=moments,counts=[[len(summary[m][n])for n in totals]for m in modes])
def page():
    data=proof()
    inputs=[source/'LookBack/sequence.json',source/'LookBack/timings.jsonl',source/'LookBack.mp4']
    records=[json.loads(v)for v in inputs[1].read_text('utf8').splitlines()]
    assert len(records)==288 and read(inputs[0])['母版摘要']==read(EV/'DeckTrace.json')['来源']
    for f,t in enumerate(records,start=1):
        p=source/'LookBack'/('%04d.png'%f)
        assert f==t['帧']and sha(p)==t['SHA256']
        with Image.open(p)as im:assert im.size==(1600,900)
    txt=(SRC/'deck_page.html').read_text('utf8').replace('__SC_DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('__SC_VIEW__',(SRC/'deck_view.js').read_text('utf8'))
    entry=EV/'deck.html'
    if not entry.exists():
        with entry.open('x',encoding='utf8',newline='\n')as h:h.write(txt)
    else:assert entry.read_text('utf8')==txt
    fixed(EV/'deck_page.json',dict(工程页面=sha(entry),引用={p.name:sha(p)for p in inputs},几何复核=sha(EV/'deck_read.json'),实渲数=288,口径='同帧的无损图与可见面分区，宽屏显示标准实渲的纵向中央区域。独立的 20∶9 实渲使用第 36 帧对拍。'))
if __name__=='__main__':
    if 'study'in sys.argv:proof()
    else:page()
