"""在本地空白播放器中加载原片。关闭自动播放和回绕，第一帧就绪后从零启动，全程不跳转。"""
from film import *
from datetime import datetime
names=dict(Ascent='初版高台',HandOver='初版斜看',TrackA='高台 A',TrackH='斜看 H',WalkIn='步行到住宅',LookBack='沿栏俯看',Palm='台面近检')
def trial(browser,folder,label):
    clip=ev/(label+'.mp4')
    source=ev/(label+'.json')
    data=read(source)
    target=folder/(label+'.html')
    expected=data['逐帧摘要通过']
    assert data['成片摘要']==digest(clip)
    w,h=data['成片']['width'],data['成片']['height']
    page=browser.new_page(viewport=dict(width=w,height=h),offline=True)
    rel='../'+clip.name if folder.parent==ev else clip.as_uri()
    with target.open('x',encoding='utf8')as f:
        f.write(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>悬海城 · {names[label]}</title><style>body{{margin:0;background:#05161d}}video{{display:block;width:100vw;height:100vh;object-fit:contain}}</style><video src="{rel}" preload="auto" controls playsinline muted></video></html>')
    page.goto(target.as_uri(),wait_until='domcontentloaded')
    page.wait_for_function("document.querySelector('video')?.readyState>=3",timeout=90000)
    page.evaluate("""async()=>{
        const v=document.querySelector('video')
        if(v.currentTime!==0||!v.paused||v.loop)throw Error('首帧状态异常')
        v.controls=false
        const q=v.getVideoPlaybackQuality()
        window.initial={total:q.totalVideoFrames,dropped:q.droppedVideoFrames,position:v.currentTime}
        window.frames=[];window.events=[]
        function next(_,r){frames.push([r.presentedFrames,r.mediaTime]);if(!v.ended)v.requestVideoFrameCallback(next)}
        v.requestVideoFrameCallback(next)
        for(const k of ['seeking','pause','playing','waiting','ended','error'])v.addEventListener(k,()=>events.push([k,v.currentTime,performance.now()]))
        window.t0=performance.now()
        await v.play()
    }""")
    page.wait_for_function("document.querySelector('video').ended",timeout=100000)
    info=page.evaluate("""()=>{
        const v=document.querySelector('video'),q=v.getVideoPlaybackQuality()
        return {width:v.videoWidth,height:v.videoHeight,ended:v.ended,mediaTime:v.currentTime,rate:v.playbackRate,total:q.totalVideoFrames,dropped:q.droppedVideoFrames,
        elapsedMs:performance.now()-t0,initial,events,frames}
    }""")
    page.close()
    assert info['ended']and info['rate']==1 and info['initial']['position']==0
    assert info['frames'] and abs(info['mediaTime']-expected/24)<.001
    assert [info['width'],info['height']]==[w,h]
    assert not any(item[0]in ('seeking','error')for item in info['events'])
    print(names[label],'首帧加载后直接播放。总帧、丢帧、读数秒',info['total'],info['dropped'],info['mediaTime'],flush=True)
    return dict(文件摘要=data['成片摘要'],原始帧数=expected,播放页=digest(target),实播=info)
def run():
    test=len(sys.argv)>1
    folder=Path(sys.argv[1])if test else ev/'Offline'
    file=folder/'test.json'if test else ev/'first_play.json'
    assert not folder.exists() and not file.exists()
    folder.mkdir()
    report=dict(脚本=digest(Path(__file__)),开始=datetime.now().isoformat(timespec='seconds'),说明='把对应原速片单独放入离线空白页面。加载时不自动播放，从零秒直接实播，一倍速，无跳转。浏览器回调与丢帧读数分开，不能等同于文件实际帧数或游戏性能。',视频={})
    with sync_playwright()as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--autoplay-policy=no-user-gesture-required','--disable-background-timer-throttling','--disable-renderer-backgrounding'])
        report['浏览器']='Windows Chrome '+browser.version
        for key in (sys.argv[2:]if test else names):
            report['视频'][key]=trial(browser,folder,key)
        browser.close()
    report['结束']=datetime.now().isoformat(timespec='seconds')
    with file.open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2)
if __name__=='__main__':run()
