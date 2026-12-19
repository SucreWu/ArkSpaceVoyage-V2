"""对照完整长片和短片。保持镜头、画幅、采样数量，逐对检查真实灰度值。"""
from rail_repeat import *
def check():
    provenance={n:sha(ev/(n+'.json'))for n in ['RailFirst','RawFirst','SeaFirst','RailCold','RailLight','rail_repeat']}
    records={}
    for n in ['RailFirst','RawFirst','SeaFirst','RailCold','RailLight']:
        data=read(ev/(n+'.json'))
        assert data.get('母版',data.get('来源'))==sha(src/'SC_Light.blend')
        assert data['脚本']==sha(src/('sample_order.py'if n in ('RawFirst','RailCold')else'distribution.py'))
        for row in data['帧']:
            assert sha(ev/row['文件'])==row['摘要']
            assert row['采样']==(6 if row['镜头']=='H'else 7)
        records[n]=data
    assert records['RailCold']['改动']==records['RailFirst']['改动']==records['RailLight']['改动']
    assert not records['RailCold']['持久数据'] and records['RawFirst']['持久数据']
    assert not records['RawFirst']['改动'] and list(records['SeaFirst']['改动'])==['SC_Tide']
    def frame(tag,key,f):
        p=ev/tag/('%04d.png'%f if tag in ('HandOver','TrackA','TrackH')else key+'_%04d.png'%f)
        a=np.asarray(Image.open(p).convert('L'),np.int16)
        assert a.shape==((540,960)if key=='H'else (720,1280))
        if tag in ('HandOver','TrackA','TrackH'):
            line=read_lines[tag][f-1]
            assert f==line['帧']and sha(p)==line['SHA256']
        return a
    read_lines={n:[json.loads(v)for v in (ev/n/'timings.jsonl').read_text('utf8').splitlines()if v.strip()]for n in ('HandOver','TrackA','TrackH')}
    table={}
    for key,tags in [('H',['HandOver','RawFirst','SeaFirst','RailLight','RailFirst','RailCold','TrackH']),('A',['RailLight','RailCold','TrackA'])]:
        data={t:[frame(t,key,f)for f in (62,63)]for t in tags}
        before={n:measure(*v)for n,v in data.items()}
        pairs=[('RailLight','RailCold'),('RailLight','Track'+key),('RailCold','Track'+key)]
        if key=='H':pairs.extend([('RawFirst','HandOver'),('RailFirst','TrackH'),('RailFirst','RailCold')])
        same={a+'_'+b:[measure(x,y)for x,y in zip(data[a],data[b])]for a,b in pairs}
        table[key]=dict(相邻灰度差=before,同帧灰度差=same)
        print(key,[(k,round(x['均差'],5))for k,x in before.items()],[(tag,[round(y['均差'],5)for y in rows])for tag,rows in same.items()],flush=True)
    summary=dict(来源=provenance,口径='SC_Light 三组独立进程从 H 开始，7 线程，6 样本，一律只拍第 62、63 帧。RawFirst 原始，SeaFirst 保留海面外观只取消其直接采样，RailFirst 只取消列车发光件直采。A 后接 H 的 RailLight 保留持久数据，RailCold 关闭。另核对两条固定复片同帧。表内差值按 8 位显示灰度统计。',说明='同帧对照依次为第 62、第 63 帧。跨帧均差指两幅连续画面的逐像素平均绝对差。比较的只是这两个时刻，未推断动态光路算法或不同机器的结果。',对照=table)
    path=ev/'sample_result.json'
    if path.exists():assert read(path)==summary
    else:
        with path.open('x',encoding='utf8')as stream:json.dump(summary,stream,ensure_ascii=False,indent=2)
if __name__=='__main__':check()
