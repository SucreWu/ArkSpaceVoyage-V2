"""在断网状态下检查工程版与独立解压版，逐段查原帧和末尾、缩放、左右图及窄屏换行。"""
from elements import *
import tempfile,zipfile
from playwright.sync_api import sync_playwright
def open_zip(path):
    folder=Path(tempfile.mkdtemp(prefix='D07_Review_')).resolve()
    with zipfile.ZipFile(path)as z:
        for item in z.namelist():
            p=(folder/item).resolve()
            assert folder in p.parents and item.isascii()
            p.parent.mkdir(exist_ok=True,parents=True)
            with p.open('xb')as file:file.write(z.read(item))
        for r in read(folder/'Index.json')['文件']:
            assert sha(folder/r['文件'])==r['SHA256']
    return folder/'index.html'
def inspect(b,entry,dc,name):
    p=b.new_page(offline=True,viewport={'width':1440,'height':966},device_scale_factor=1)
    p.set_default_timeout(120000)
    errs=[]
    p.on('pageerror',lambda e:errs.append(str(e)))
    p.on('console',lambda m:errs.append(m.text[:256])if m.type=='error'else None)
    p.on('request',lambda req:errs.append(req.url[:90])if req.url.startswith(('http:','https:'))else None)
    p.goto(entry.as_uri(),wait_until='load')
    p.wait_for_function('get("movie").readyState>=1')
    def images():
        p.evaluate('async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()));return true}')
    images()
    # 让播放器完成首屏海报的绘制，再记录宽窄视口截图。
    p.wait_for_timeout(850)
    def width():
        w=p.evaluate("document.documentElement.scrollWidth")
        assert w==p.viewport_size['width'],(w,p.viewport_size)
        return w
    widths=[]
    for w in (1440,1110,768,390,350):
        p.set_viewport_size({'width':w,'height':966})
        widths.append(width())
        if w in (390,1440):p.screenshot(path=str(dc/(name+str(w)+'.png')))
    p.set_viewport_size({'width':1250,'height':864})
    documents=p.evaluate("items")
    refs=[]
    for film in documents['movies']:refs.extend([film['url'],film['poster']])
    for pair in documents['compare']:refs.extend([pair[1][0],pair[2][0]])
    for row in documents['stills']:refs.append(row[1])
    refs+=p.locator('.more a').evaluate_all("els=>els.map(el=>el.getAttribute('href'))")
    for path in refs:assert (entry.parent/path).is_file(),path
    records=[]
    assert p.locator('.tracks button').count()==len(documents['movies'])==5
    for k,film in enumerate(documents['movies']):
        p.locator('.tracks button').nth(k).click()
        p.wait_for_function("""f=>{const v=get('movie');return v.readyState>=1&&v.currentSrc.endsWith(f.url)&&Math.abs(v.duration-f.frames/24)<.0001}""",arg=film)
        assert p.locator('#clip').get_attribute('href')==film['url']
        assert p.locator('#stops button').count()==len(film['stops'])
        stats=[]
        for j,(frame,title)in enumerate(film['stops']):
            p.locator('#stops button').nth(j).click()
            p.wait_for_function("""n=>{let v=get('movie');return !v.seeking&&v.readyState>=2&&Math.abs(v.currentTime-(n-.5)/24)<.002&&get('readout').textContent.startsWith(String(n).padStart(3,'0'))}""",arg=frame)
            assert p.locator('#stops button[aria-pressed=true]').count()==1
            assert p.locator('#stops button[aria-pressed=true]').text_content().endswith(title)
            stats.append(frame)
            width()
        p.evaluate("async()=>{let v=get('movie');v.currentTime=v.duration-.36;await v.play()}")
        p.wait_for_function("get('movie').ended")
        records.append(dict(原片=film['url'],关键帧=stats,片尾=p.locator('#readout').text_content()))
        print('已测试',name,film['url'],len(stats),'处',flush=True)
    for w in (390,1440):
        p.set_viewport_size({'width':w,'height':970})
        for field,key,total in [('choices','compare',6),('views','stills',12)]:
            buttons=p.locator('#'+field+' button')
            assert buttons.count()==total
            for k in range(total):
                buttons.nth(k).click()
                images()
                width()
                row=documents[key][k]
                if key=='compare':
                    assert p.locator('#pair-left a').get_attribute('href')==row[1][0]
                    assert p.locator('#pair-right a').get_attribute('href')==row[2][0]
                else:assert p.locator('#single a').get_attribute('href')==row[1]
        p.locator('#views button').nth(1).click()
        images()
        p.locator('#shots').screenshot(path=str(dc/(name+'Shots'+str(w)+'.png')))
    assert not errs,errs
    p.close()
    return dict(页面=sha(entry),引用数=len(refs),宽度=widths,播放器=records,成对对照=6,实景原幅=12,错误=errs)
def run(name):
    dst=EV/name
    dst.mkdir(exist_ok=False)
    path=EV/'SC_D07_Review.zip'
    assert read(EV/'tour.json')['归档']==sha(path)
    portable=open_zip(path)
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
        result=dict(归档=sha(path),浏览器=b.version,说明='逐个本机预览。每个关键帧定位后，另从末尾前 0.36 秒实播至结束。整片从头实播、时间戳与逐帧 SSIM 在 v007 记录。',截图目录=name)
        for label,k,entry in [('离线版','Zip',portable),('工程版','Local',EV/'tour.html')]:
            result[label]=inspect(b,entry,dst,k)
        b.close()
    rec(EV/'tour_test.json',result)
if __name__=='__main__':run(sys.argv[1])
