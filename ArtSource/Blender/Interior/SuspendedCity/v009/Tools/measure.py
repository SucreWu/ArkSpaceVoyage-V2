"""分段保留明细与预算结果。桌面短检和原始帧缺失时永远不签手机预算。"""
from pathlib import Path
from statistics import median
from math import ceil, isfinite
import csv, json, sys

SEGMENTS=('B-G','G-D','D-H','H-J','A-A1','A1-F','F-F1','C')
BUDGET=dict(fps=30,medianMs=33.3,p95Ms=36,longCountPerMinute=3,hwmBytes=1600000000)

def read_table(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def p95(data):
    data=sorted(data)
    return data[ceil(len(data)*.95)-1] if data else None

def timing(rows):
    dt=[float(r['dtMs']) for r in rows]
    if not dt:
        return {}
    duration=sum(dt)/1000
    long=sum(x>50 for x in dt)
    by_thread={}
    for field in ['gameMs','drawMs','gpuMs']:
        valid=[float(x[field]) for x in rows if 0<float(x[field])<1e6]
        by_thread[field]=dict(samples=len(valid),median=median(valid),p95=p95(valid)) if valid else None
    return dict(samples=len(dt),duration=duration,fps=len(dt)/duration,medianMs=median(dt),p95Ms=p95(dt),maxMs=max(dt),
                longCount=long,longCountPerMinute=long*60/duration,threads=by_thread)

def memory(rows):
    def peak(field):
        v=max([int(r.get(field,0)) for r in rows]+[0])
        return v or None
    rss=[int(r.get('rssBytes',0)) for r in rows if int(r.get('rssBytes',0))>0]
    hwm=peak('hwmBytes')
    return dict(samples=len(rows),rssFirstBytes=rss[0] if rss else None,rssLastBytes=rss[-1] if rss else None,
                rssMedianBytes=median(rss) if rss else None,rssPeakBytes=peak('rssBytes'),
                rssPeakMiB=max(rss)/1048576 if rss else None,hwmBytes=hwm,hwmMiB=hwm/1048576 if hwm else None,
                uePeakPhysical=peak('peakPhysical'),swapPeakBytes=peak('swapBytes'))

def measure(root,device=None):
    frames=read_table(root/'frames.csv')
    mem=read_table(root/'memory.csv')
    if not frames or not mem:
        raise ValueError('缺少原始帧或内存样本')
    for i,row in enumerate(frames):
        dt=float(row['dtMs'])
        if dt<=0 or not isfinite(dt):
            raise ValueError('帧间隔无效')
        if i+1<len(frames) and abs(float(row['s'])+dt*.001-float(frames[i+1]['s']))>.00001:
            raise ValueError('存在不连续的帧记录')
    is_phone=bool(device and device.get('physical') and device.get('sha256') and device.get('model'))
    if is_phone and device.get('loggedSamples') and int(device['loggedSamples'])!=len(frames):
        raise ValueError('日志中的样本数和拉取的原始帧数不一致')
    results={'scope':'安卓独立样段' if is_phone else '采集程序自检，禁作手机结论','target':BUDGET,
             'method':'以区间起始时刻归类，帧数除以实测总秒数。P95 用向上取整的最近秩。长帧严格大于 50 毫秒。线程时间为可用计数，无法取到的留空。内存按内核进程 VmRSS、VmHWM 取值，峰值含启动期，MiB 除以 1048576。未叠加交换、PSS 或纹理估值。',
             'loadedAt':float(frames[0]['s']),'memory':memory(mem),'periods':{}}
    empty=[r for r in mem if float(r['s'])<float(frames[0]['s'])]
    results['preload']=memory(empty)
    for name in ('warmup','stable','heatup','hot'):
        rows=[r for r in frames if r['period']==name]
        if not rows: raise ValueError('缺少区间 '+name)
        t0=float(rows[0]['s'])
        item=timing(rows)
        item['start']=t0
        item['memory']=memory([r for r in mem if t0<=float(r['s'])<t0+item['duration']+.000001])
        item['sections']={s:timing([r for r in rows if r['section']==s]) for s in SEGMENTS}
        found={k:v['p95Ms'] for k,v in item['sections'].items() if v}
        item['worstP95']=max(found,key=found.get) if found else None
        item['status']='仅记录'
        if name in ('stable','hot'):
            item['status']='待验'
            if (is_phone and item['duration']>=83 and len(found)==len(SEGMENTS)
                and item['memory']['samples']>=20 and item['memory']['hwmBytes']
                and device.get('verifiedRoute')):
                item['checks']={k:item[k]<=BUDGET[k] for k in ['medianMs','p95Ms','longCountPerMinute']}
                item['checks']['fps']=item['fps']>=BUDGET['fps']
                item['checks']['hwmBytes']=item['memory']['hwmBytes']<=BUDGET['hwmBytes']
                item['status']='达到数值目标' if all(item['checks'].values()) else '未达到数值目标'
        results['periods'][name]=item
    dest=root/'summary.json'
    dest.write_text(json.dumps(results,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print('统计写入',dest)
    return results

if __name__=='__main__':
    data=Path(sys.argv[1])
    device=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig')) if len(sys.argv)>2 else None
    measure(data,device)
