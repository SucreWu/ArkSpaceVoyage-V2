"""离线逐章定位，再以一倍速播放到末尾。记录浏览器播放读数，保留与设备测试的区别。"""
from reel import *
def run(work,trial):
    src=(work if trial else EV)/movie
    doc=read(work/'Result.json')
    assert doc['小样']==trial and doc['SHA256']==sha(src)
    out=work/'Test.json'if trial else EV/'reel_play.json'
    assert not out.exists()
    t=doc['复核']['总帧数']/24
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--autoplay-policy=no-user-gesture-required','--disable-background-timer-throttling','--disable-renderer-backgrounding'])
        p=b.new_page(offline=True,viewport={'width':1920,'height':1080})
        p.set_default_timeout(100000)
        p.goto(src.as_uri(),wait_until='domcontentloaded')
        p.wait_for_function('document.querySelector("video")?.readyState>=2')
        p.evaluate('()=>{let v=document.querySelector("video");v.pause();v.controls=false;v.muted=true;v.loop=false}')
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        stamps=[]
        for r in doc['章节']:
            x=r['开始秒']+.5
            p.evaluate('t=>{document.querySelector("video").currentTime=t}',x)
            p.wait_for_function('t=>{let v=document.querySelector("video");return !v.seeking&&v.readyState>=2&&Math.abs(v.currentTime-t)<0.001}',arg=x)
            k=p.evaluate("""async()=>{let v=document.querySelector('video');await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));return [v.currentTime,v.videoWidth,v.videoHeight]}""")
            assert k==[x,1920,1080]
            stamps.append(k[0])
            if r['章节'] in (1,5,7,10,13,17):
                p.screenshot(path=str(work/('Seek%02d.png'%r['章节'])))
        p.close()
        p=b.new_page(offline=True,viewport={'width':1920,'height':1080})
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto((SRC/'reel.html').as_uri(),wait_until='domcontentloaded')
        p.set_content('<!doctype html><meta charset="UTF-8"><body style="margin:0"><video preload="auto" muted src="'+src.as_uri()+'"></video></body>')
        p.wait_for_function("document.querySelector('video')?.readyState>=3",timeout=90000)
        p.evaluate("""async()=>{
            const v=document.querySelector('video')
            v.pause();v.controls=false;v.muted=true;v.loop=false;v.playbackRate=1
            while(v.readyState<3||v.seeking)await new Promise(r=>setTimeout(r,30))
            window.times=[];window.events=[]
            const initial=v.getVideoPlaybackQuality()
            window.initial=[initial.totalVideoFrames,initial.droppedVideoFrames,v.currentTime]
            for(let event of ['error','playing','waiting','ended'])v.addEventListener(event,()=>events.push([event,v.currentTime]))
            function frame(_,m){times.push([m.presentedFrames,m.mediaTime]);if(!v.ended)v.requestVideoFrameCallback(frame)}
            v.requestVideoFrameCallback(frame)
            window.before=performance.now()
            await v.play()
        }""")
        p.wait_for_function("document.querySelector('video').ended",timeout=230000)
        stats=p.evaluate("""()=>{let v=document.querySelector('video'),q=v.getVideoPlaybackQuality()
            return {ended:v.ended,position:v.currentTime,rate:v.playbackRate,total:q.totalVideoFrames,dropped:q.droppedVideoFrames,initial,ms:performance.now()-before,events,times}}""")
        assert stats['initial'][2]==0 and stats['total']>=doc['复核']['总帧数']-1
        assert stats['ended']and stats['rate']==1 and abs(stats['position']-t)<.002 and stats['times']
        assert not any(row[0]=='error'for row in stats['events'])and not errors
        report=dict(片源=sha(src),浏览器='Windows Chrome '+b.version+'，离线无头窗口',仅限='单片实播与章节定位。浏览器播放数据不表示 UE 移动帧率。',章节到达秒=stamps,实际播放=stats,脚本=sha(SRC/'reel_play.py'))
        rec(out,report)
        print('离线实播到',t,'秒，章节定位',len(stamps),'次，总帧与丢帧',stats['total'],stats['dropped'])
        b.close()
if __name__=='__main__':
    if len(sys.argv)>1:run(Path(sys.argv[1]),True)
    else:run(EV/'Reel',False)
