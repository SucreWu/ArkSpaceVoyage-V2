"""在独立后台读取实走母版的渲染设置和 Cycles 设备。时间按逐帧计，不把并行时长相加当作等待时间。"""
from pathlib import Path
from statistics import median
import json,hashlib,subprocess,sys
SRC=Path(__file__).resolve().parent
EV=SRC.parents[4]/'Saved/Cabin/SuspendedCity'/SRC.name
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def device(exe):
    path=SRC/'SC_Recall.blend'
    params=read(EV/'LookBack/sequence.json')
    assert sha(path)==params['母版摘要']
    code="""import json,bpy
s=bpy.context.scene
p=bpy.context.preferences.addons['cycles'].preferences
p.refresh_devices()
r=dict(版本=bpy.app.version_string,引擎=s.render.engine,场景设备=s.cycles.device,设备=[dict(名称=d.name,类型=d.type)for d in p.devices])
print('D07_'+json.dumps(r))"""
    run=subprocess.run([exe,'--background','--factory-startup','--disable-autoexec',str(path),'--python-exit-code','1','--python-expr',code],capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    result=json.loads(next(line for line in run.stdout.splitlines() if line.startswith(b'D07_'))[4:])
    assert result['版本']==params['版本']and result['引擎']==params['渲染器']
    result.update(母版=sha(path),渲染脚本=sha(SRC/'track.py'))
    return result
def check(exe):
    doc=EV/'render_cost.json'
    result=read(doc)['渲染环境']if doc.is_file()else device(exe)
    assert result['母版']==sha(SRC/'SC_Recall.blend')and result['渲染脚本']==sha(SRC/'track.py')
    data={}
    for label in ('TrackA','TrackH','WalkIn','LookBack','Palm','Ascent','HandOver'):
        p=EV/label
        info=read(p/'sequence.json')
        rows=[json.loads(line)for line in (p/'timings.jsonl').read_text('utf8').splitlines()if line.strip()]
        n=info['预期区间'][1]
        assert [r['帧']for r in rows]==list(range(1,n+1))
        costs=[r['帧耗秒']for r in rows]
        data[label]=dict(记录摘要=sha(p/'timings.jsonl'),帧数=n,播放秒=n/info['帧率'],分辨率=[info['宽'],info['高']],每像素采样=info['采样'],单帧中位秒=round(median(costs),3),单帧最短秒=min(costs),单帧最长秒=max(costs),记录内渲染合计小时=round(sum(costs)/3600,4))
    report=dict(渲染环境=result,说明='同一台电脑的 Blender 初始配置，未改变计算设备或系统设置。CPU 渲染时间取各片实际出图记录，包含当时其他任务、热状态和缓存的影响。各片可能重叠渲染，不能把各条用时相加作为总等待时间。离线出图耗时与播放器、游戏帧率分开。',视频=data,脚本=sha(Path(__file__)))
    if doc.exists():assert read(doc)==report
    else:
        with doc.open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(result['场景设备'],result['设备'],data['LookBack'])
if __name__=='__main__':check(sys.argv[1]if len(sys.argv)>1 else 'blender')
