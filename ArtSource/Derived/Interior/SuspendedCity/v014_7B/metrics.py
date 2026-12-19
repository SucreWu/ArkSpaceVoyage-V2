"""分析正式游戏的分组漫游日志。按真实样本计算，不用引擎固定帧率推测手机表现。"""
from pathlib import Path
import csv, json, sys, re, math, statistics, collections
def dump(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
def table(file,header,rows):
    with file.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
def metrics(frames):
    if not frames:return None
    def perc(a,p):
        return round(sorted(a)[math.ceil(len(a)*p)-1],3) if a else None
    t=[v[4] for v in frames]
    gpu=[v[7] for v in frames if v[7]>0]
    seconds=sum(t)/1000.
    return dict(frames=len(t),seconds=round(seconds,3),average=round(len(t)/seconds,2),median=round(statistics.median(t),3),
        p95=perc(t,.95),peakMiB=max(v[3] for v in frames),over50=sum(x>50 for x in t),
        perMinute=round(sum(x>50 for x in t)*60/seconds,3),over500=sum(x>500 for x in t),
        worst=max(t),gpuValid=len(gpu),gpuP95=perc(gpu,.95),gameP95=perc([v[5] for v in frames],.95),renderP95=perc([v[6] for v in frames],.95))
def phases(vals):
    out=[]
    for a in vals:
        if not out or out[-1]!=a:out.append(a)
    return out
def within(a,seq):
    return any(a[i:i+len(seq)]==seq for i in range(0,len(a)-len(seq)+1))
def read_samples(lines):
    readings=[]
    groups=[]
    for n,line in enumerate(lines,1):
        m=re.search(r'^\s*(\d+\.\d+).+漫游采样 场景=(\S+) 常驻=([\d.]+) 帧=([\d.,/]+)',line)
        if not m:continue
        stamp,scene,ram=float(m[1]),m[2],float(m[3])
        values=[]
        for s in m[4].split(','):
            if not s:continue
            v=list(map(float,s.split('/')))
            if len(v)!=4 or not all(math.isfinite(a) and a>=0 for a in v):raise RuntimeError(f'采样记录不完整，原日志第 {n} 行')
            values.append(v)
        groups.append([n,stamp,scene,ram,len(values),round(sum(v[0] for v in values),2)])
        for j,v in enumerate(values):
            readings.append([n,stamp,scene,ram,*v,j+1])
    return readings,groups
def intervals(folder,readings,events):
    marks=folder/'marks.csv'
    if not marks.exists():return None
    with marks.open(encoding='utf-8-sig') as f:rows=list(csv.reader(f))[1:]
    out=[]
    warnings=[]
    periods=[]
    start=None
    tags=('stable','hot','cold')
    for row in rows:
        if len(row)<6:continue
        label=row[2]
        if label in tags:
            if start:warnings.append('前一段未记录结束 '+start[2])
            start=row
            periods=[row]
        elif start:
            periods.append(row)
            if label!='finish':continue
            try:
                a,b=float(start[0]),float(row[0])
            except ValueError:
                warnings.append('设备时间不可用 '+start[2])
                start=None
                continue
            # 以整组实际帧时之和约束边界。剔除两端跨过打标时刻的残组，保留原始记录。
            duration=collections.Counter()
            for v in readings:
                if a<v[1]<=b:duration[v[0]]+=v[4]/1000
            samples=[v for v in readings if a<v[1]<=b and v[1]-duration[v[0]]>=a]
            issue=[]
            if any(i[3]!='True' or i[4]!=start[4] or i[2] in ('lock','home','back') for i in periods):issue.append('有前后台或进程变化')
            if any(i[5] for i in periods):issue.append('期间有截图')
            if any(a<=t<=b and ('ON_PAUSE' in text or 'onPause' in text) for _,t,text in events):issue.append('检测到应用暂停')
            if not samples or b<=a:issue.append('缺少完整采样组')
            d=metrics(samples)
            if d and d['seconds']<.90*(b-a)-2:issue.append('采样时长与设备时长差异较大')
            out.append(dict(tag=start[2],start=a,end=b,wallSeconds=round(b-a,3),metrics=d,
                       phases=phases(v[2] for v in samples),caution=issue))
            start=None
    if start:warnings.append('最后一段未记录结束 '+start[2])
    table(folder/'periods.csv',['标记','起始设备秒','结束设备秒','完整组时长秒','平均帧率','中位毫秒','P95毫秒','长帧每分','最大毫秒','常驻峰MiB','需复核'],
          [[w['tag'],w['start'],w['end'],*[(w['metrics'] or {}).get(key) for key in ('seconds','average','median','p95','perMinute','worst','peakMiB')],'、'.join(w['caution'])] for w in out])
    return dict(windows=out,warnings=warnings,marks=dict(collections.Counter(row[2] for row in rows if len(row)>=3)))
def analyse(folder):
    lines=(folder/'run.log').read_text('utf8',errors='replace').splitlines()
    frames,groups=read_samples(lines)
    header=['日志行','该组输出Unix秒','场景','组末常驻MiB','间隔毫秒','游戏线程毫秒','渲染线程毫秒','GPU毫秒','组内序号']
    result={'groups':len(groups),'all':metrics(frames)}
    table(folder/'frames.csv',header,frames)
    table(folder/'memory.csv',['日志行','组输出Unix秒','场景','常驻MiB','组帧数','组时长毫秒'],groups)
    table(folder/'over50.csv',header,[x for x in frames if x[4]>50])
    by=collections.defaultdict(list)
    for x in frames:by[x[2]].append(x)
    result['phases']=phases(v[2] for v in groups)
    result['byPhase']={k:metrics(v) for k,v in by.items()}
    result['cityOnly']=metrics([v for v in frames if v[2].startswith('D07')])
    result['visits']=len(by['进舰'])
    result['leaves']=len(by['离舰'])
    important=[]
    critical=[]
    inst=[]
    psowrite=[]
    readback=[]
    events=[]
    pids=[]
    start=None
    for i,line in enumerate(lines,1):
        if '漫游采样 场景=' in line:continue
        if re.search('星碑|相框|悬海城|客梯复用|观景梯|舰内场景就绪|VulkanPSO|pipeline cache file|[Mm]emory map bulk|AndroidThunkJava|bUseExternalFilesDir|UseExternalFilesDir|Path override|shaderplatform=|Mobile.ShadingPath:|MSAA|APP_EVENT_STATE_|GameActivity.on(Pause|Resume)|Log[A-Za-z]+: (Error|Fatal):|Fatal signal|FATAL EXCEPTION|ANR in |黑屏|图片损坏|未能|重启|Fatal error|Failed to (load|find)|Internal error|Missing [Aa]sset',line):
            important.append(f'{i}\t{line.strip()}')
        if re.search(r'Log[A-Za-z]+: (Error|Fatal):|FATAL EXCEPTION|ANR in |Fatal signal|SaveArrayToFile|Fatal error|Failed to save device pipeline|Failed to (?:load|find).*?(?:/Game/|SuspendedCity|\.uasset|\.umap)|Missing [Aa]sset|无法写入|无法备份|无法更新',line):
            critical.append([i,line.strip()[:380]])
        hit=re.match(r'^\s*(\d+\.\d+)\s+(\d+)',line)
        if not hit:continue
        ts=float(hit[1])
        if 'Saved device pipeline cache file' in line:psowrite.append([i,ts,line.partition('Saved device')[2].strip()])
        if re.search(r'(?:Loaded|loaded|Loading|Found|using|Read).*?VulkanPSO.cache',line):readback.append([i,ts,line.strip()[-180:]])
        if 'APP_EVENT_STATE_' in line or 'GameActivity.onResume' in line or 'GameActivity.onPause' in line:
            events.append([i,ts,line.strip()[-155:]])
        if '观景梯启动' in line:start=(i,ts)
        elif '观景梯到站' in line and start:
            g=[x for x in frames if x[2]=='D07观景梯' and start[0]<=x[0]<=i+6]
            h=re.search(r'脚底高度 ([-\d.]+)',line)
            inst.append(dict(line=start[0],endLine=i,start=start[1],end=ts,seconds=round(ts-start[1],3),height=float(h[1]) if h else None,metrics=metrics(g)))
            start=None
    result.update(lifts=inst,errors=critical,cacheSaved=psowrite,cacheRead=readback,lifecycle=events)
    result['platforms']=sorted(set(m for s in lines for m in re.findall(r'shaderplatform="([^"]+)"',s)))
    result['mappedWarnings']=sum('Memory map bulk data from chunk' in line and 'FAILED' in line for line in lines)
    result['selected']=[s.split('更新相框选择 ')[-1] for s in lines if '更新相框选择 ' in s]
    result['cameraLoads']=[s.split('登舰读取相框 ')[-1] for s in lines if '登舰读取相框 ' in s]
    result['photos']=[s.split('相框显示 ')[-1] for s in lines if '相框显示 ' in s]
    result['paused']=sum('APP_EVENT_STATE_ON_PAUSE' in s for s in lines)
    result['resumed']=sum('APP_EVENT_STATE_ON_RESUME' in s for s in lines)
    table(folder/'lift.csv',['启动日志行','到站日志行','启动秒','到站秒','用时秒','到站高度米','升降最长间隔毫秒','升降中超过500毫秒次数'],
          [[x['line'],x['endLine'],x['start'],x['end'],x['seconds'],x['height'],(x['metrics'] or {}).get('worst'),(x['metrics'] or {}).get('over500')] for x in inst])
    table(folder/'long500.csv',header,[x for x in frames if x[4]>500])
    (folder/'events.log').write_text('\n'.join(important)+'\n','utf8')
    if (folder/'marks.csv').exists():result['timed']=intervals(folder,frames,events)
    dump(folder/'metrics.json',result)
    return result
if __name__=='__main__':
    for name in sys.argv[1:]:
        d=analyse(Path(name))
        print(Path(name).name,'样本组',d['groups'],'航区',len(d['phases']),'错误',len(d['errors']),'缓存写入',len(d['cacheSaved']),'映射告警',d['mappedWarnings'],'D07',d['cityOnly'])
