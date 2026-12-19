"""把本次创建的压缩包独立展开，在断网浏览器中检查本地资源、筛选、三维画面和返回路径。"""
from webchrome import *
from pathlib import PurePosixPath
import subprocess,tempfile,zipfile
def unzip(archive):
    out=Path(tempfile.mkdtemp(prefix='D07_Kit_')).resolve()
    with zipfile.ZipFile(archive)as z:
        assert z.testzip()is None
        for name in z.namelist():
            key=PurePosixPath(name)
            assert not key.is_absolute()and '..'not in key.parts and name.isascii()
            target=(out/name).resolve()
            assert out in target.parents
            target.parent.mkdir(exist_ok=True,parents=True)
            raw=z.read(name)
            assert sha(EV/'Kit'/name)==hashlib.sha256(raw).hexdigest()
            with target.open('xb')as f:f.write(raw)
    subprocess.run([sys.executable,'-X','utf8','verify.py'],cwd=out,check=True)
    return out
def review(tag):
    kit=EV/'Kit'
    archive=BIN/'SC_D07_Kit.zip'
    assert sha(archive)==read(EV/'kit_release.json')['交付']['sha256']and not(EV/'kit_test.json').exists()
    opened=unzip(archive)
    proof=EV/tag
    proof.mkdir(exist_ok=False)
    issues=[]
    widths=[]
    totals=[]
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
        p=b.new_page(offline=True,device_scale_factor=1,viewport={'width':1440,'height':965})
        p.set_default_timeout(120000)
        p.on('pageerror',lambda e:issues.append(str(e)))
        p.on('console',lambda m:issues.append(m.text[:200])if m.type=='error'else None)
        p.on('request',lambda r:issues.append(r.url[:90])if r.url.startswith(('https:','http:'))else None)
        url=(opened/'review.html').as_uri()
        p.goto(url)
        p.evaluate("async()=>{await document.fonts.ready;await Promise.all([...document.images].map(el=>el.decode()))}")
        all_files=p.locator('[href],[src]').evaluate_all("els=>els.map(x=>x.getAttribute('href')||x.getAttribute('src'))")
        for f in all_files:
            if f.startswith('#'):assert p.locator(f).count()==1
            else:assert (opened/f).is_file(),f
        assert len([f for f in all_files if f.endswith('.glb')])==61
        for w in (1440,982,768,390,360):
            p.set_viewport_size({'width':w,'height':965})
            size=p.evaluate('document.documentElement.scrollWidth')
            assert size==w,(w,size)
            widths.append(size)
            title=p.locator('h1').evaluate("e=>({text:e.innerText,lines:e.offsetHeight/parseFloat(getComputedStyle(e).lineHeight)})")
            assert title['text'].split()==['悬海城','错台长街']and 1.93<title['lines']<2.07,title
            if w in [1440,390]:p.screenshot(path=str(proof/('Site'+str(w)+'.png')))
            for btn in p.locator('.filters button').all():
                btn.click()
                tag=btn.get_attribute('data-id')
                n=p.locator('.row:visible').count()
                assert n and p.locator('#count').text_content()==str(n)+' 项'
                assert p.locator('.row').count()==21 and p.evaluate('document.documentElement.scrollWidth')==w
                if w==1440:totals.append([tag,n])
            p.locator("button[data-id=All]").click()
            p.evaluate("window.scrollTo(0,0)")
        assert totals[0]==['All',21]and sum(v for k,v in totals[1:])==21
        p.set_viewport_size({'width':1500,'height':1050})
        p.locator('a.start').click()
        p.wait_for_function("window.audit?.state.ready && document.getElementById('busy').hidden")
        assert p.url==(opened/'viewer.html').as_uri()
        a=capture(p,proof/'Kiosk.png')
        assert a['state']['group']=='Kiosk' and a['亮度标准差']>3
        p.locator('#assets button').last.click()
        p.wait_for_function("window.audit?.state.ready && document.getElementById('busy').hidden")
        q=capture(p,proof/'Second.png')
        assert q['state']['group']!=a['state']['group'] and q['亮度标准差']>3
        p.locator('a[href="review.html"]').click()
        p.wait_for_url(url)
        assert not issues,issues
        data=dict(归档摘要=sha(archive),方法='按归档逐文件展开到新的独立目录，SHA256 比对后直接执行包中 verify.py。离线打开说明页，逐宽检查每个筛选，核对资源，再从页面进入三维观察台，切换模型并返回。',浏览器=b.version,视口宽=widths,筛选=totals,资源引用=len(all_files),入口=a,切换=q,返回成功=True,错误=issues,截图目录=proof.name)
        print('归档离线检查',widths,totals,len(all_files),'错误',issues,flush=True)
        b.close()
    rec(EV/'kit_test.json',data)
if __name__=='__main__':review(sys.argv[1])