"""校对连续原始帧、封装无剪切视频，在本机浏览器从头实播到结束。"""
import sys,json,hashlib,subprocess,time
from pathlib import Path
from fractions import Fraction
from playwright.sync_api import sync_playwright
import numpy as np
from PIL import Image
src=Path(__file__).resolve().parent
ev=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def read(path):return json.loads(path.read_text('utf8'))
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def scan(folder):
    d=ev/folder
    inp=read(d/'sequence.json')
    framecount=inp['预期区间'][1]
    assert inp['预期区间'][0]==1 and len(list(d.glob('*.png')))==framecount
    assert digest(src/inp['来源'])==inp['母版摘要']
    rows=[json.loads(s) for s in (d/'timings.jsonl').read_text('utf8').splitlines() if s.strip()]
    assert [r['帧'] for r in rows]==list(range(1,framecount+1))
    changes=[]; last=None; durations=[]; meters=[]
    for row in rows:
        i=row['帧']
        f=d/('%04d.png'%i)
        assert digest(f)==row['SHA256']
        with Image.open(f) as im:
            assert im.size==(inp['宽'],inp['高'])
            # 用灰度绝对差查相邻帧的跳切风险。保留原件，不向视频加入补间帧或平滑滤镜。
            data=np.asarray(im.convert('L'),dtype=np.int16)
        if last is not None:
            delta=np.abs(data-last)
            changes.append([i,round(float(delta.mean()),5),round(float(np.percentile(delta,99)),3),round(float(data.mean()),5)])
        last=data
        durations.append(row['帧耗秒'])
    q=np.array(changes)
    return {'输入':inp,'逐帧摘要通过':len(rows),'原图摘要种类':len(set(k['SHA256'] for k in rows)),'相邻差口径':'未压缩 PNG 解码后的 8 位亮度绝对差。第 2 帧起记录帧号、均差、P99 差及本帧均值。仅提示需重点复看帧。','相邻均差分位':np.percentile(q[:,1],[0,50,95,100]).tolist(),'差值最高的五帧':sorted(changes,key=lambda r:-r[1])[:5],'差值':changes,'实渲帧耗秒中位':round(float(np.median(durations)),4),'实渲合计秒':round(sum(durations),3)}
def encode(folder,info):
    dest=ev/(folder+'.mp4')
    inp=info['输入']
    count=info['逐帧摘要通过']
    if not dest.exists():
        cmd=['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-n','-framerate','24','-start_number','1','-i',str(ev/folder/'%04d.png'),'-frames:v',str(count),'-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-an','-c:v','libx264','-threads','6','-crf','15','-preset','medium','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(dest)]
        subprocess.run(cmd,check=True)
    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=duration,codec_name,nb_read_frames,width,height,avg_frame_rate,pix_fmt,color_space','-of','json',str(dest)]))['streams'][0]
    assert int(stream['nb_read_frames'])==count and stream['width']==inp['宽'] and stream['height']==inp['高']
    assert abs(float(stream['duration'])-count/24)<.001 and Fraction(stream['avg_frame_rate'])==24
    times=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',str(dest)]))['frames']
    gap=max(abs(float(r['best_effort_timestamp_time'])-i/24) for i,r in enumerate(times))
    assert gap<.00001
    info.update({'成片':stream,'编码':'FFmpeg libx264，CRF 15，逐帧 24 fps，BT.709，无声，无转场和插帧。','成片摘要':digest(dest),'时间戳最大偏差秒':gap})
    return dest
def play(dest,info):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--autoplay-policy=no-user-gesture-required','--disable-background-timer-throttling','--disable-renderer-backgrounding'])
        w,h=info['成片']['width'],info['成片']['height']
        p=browser.new_page(viewport=dict(width=w,height=h),offline=True)
        p.goto(dest.as_uri(),wait_until='domcontentloaded')
        p.wait_for_selector('video',state='attached')
        p.evaluate("""async()=>{let v=document.querySelector('video');v.pause();v.controls=false;v.muted=true;v.loop=false;v.currentTime=0;v.playbackRate=1;while(v.readyState<3)await new Promise(r=>setTimeout(r,30));window.t=[];window.samples=[];function next(_,m){samples.push([m.presentedFrames,m.mediaTime]);if(!v.ended)v.requestVideoFrameCallback(next)}v.requestVideoFrameCallback(next);for (let k of ['playing','waiting','ended','error','timeupdate'])v.addEventListener(k,()=>t.push([k,v.currentTime,performance.now()]));window.start=performance.now();await v.play()}""")
        p.wait_for_function("document.querySelector('video').ended",timeout=60000)
        results=p.evaluate("""()=>{let v=document.querySelector('video');let q=v.getVideoPlaybackQuality();return {ended:v.ended,mediaTime:v.currentTime,duration:v.duration,playbackRate:v.playbackRate,decodedFrames:q.totalVideoFrames,droppedFrames:q.droppedVideoFrames,elapsedMs:performance.now()-start,events:t,videoFrameCallbacks:samples}}""")
        results['浏览器']='Windows Chrome 无头模式，本地文件，版本 '+browser.version
        assert results['ended'] and abs(results['mediaTime']-info['逐帧摘要通过']/24)<.001
        assert results['videoFrameCallbacks'] and not any(row[0]=='error' for row in results['events'])
        info['实际播放']=results
        browser.close()
if __name__=='__main__':
    for folder in sys.argv[1:]:
        record=ev/(folder+'.json')
        if record.exists():raise FileExistsError('首次实播报告已存在，保留原始记录。')
        report=scan(folder)
        dest=encode(folder,report)
        play(dest,report)
        with record.open('x',encoding='utf8')as h:json.dump(report,h,ensure_ascii=False,indent=2)
        print('逐帧与实播复核',folder,report['成片'],'播放丢帧',report['实际播放']['droppedFrames'],report['差值最高的五帧'],flush=True)