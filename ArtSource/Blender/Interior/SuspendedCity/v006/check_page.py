"""本机 Chrome 离线逐页点开前后对照，检查资源、屏幕适配和原件链接。"""
import json,sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname
from playwright.sync_api import sync_playwright
ev=Path(sys.argv[1])
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    p=b.new_page(viewport={'width':1540,'height':1690},offline=True)
    p.set_default_timeout(10000)
    errors=[]
    p.on('pageerror',lambda ex:errors.append(str(ex)))
    p.goto((ev/'review.html').as_uri(),wait_until='load')
    p.add_style_tag(content='html {scroll-behavior:auto!important}')
    seen=set()
    imgs=set()
    def verify():
        urls=p.evaluate('Array.from(document.images).filter(x=>x.complete&&!x.naturalWidth).map(i=>i.src)')
        if urls:print('缺图',urls,flush=True)
        p.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth)')
        seen.update(p.locator('a').evaluate_all('xs=>xs.map(q=>q.href)'))
        imgs.update(p.locator('img').evaluate_all('xs=>xs.map(q=>q.src)'))
    verify()
    height=p.locator('#board').evaluate('q=>Math.ceil(q.getBoundingClientRect().bottom)+18')
    p.set_viewport_size(dict(width=1540,height=height))
    p.screenshot(path=str(ev/'board.png'))
    tests=0
    for panel in p.locator('[data-vars]').all():
        for btn in panel.locator('button').all():
            btn.click()
            verify()
            assert btn.get_attribute('aria-pressed')=='true'
            tests+=1
        panel.locator('button').first.click()
    sizes=[]
    for w in [1540,1024,768,390]:
        p.set_viewport_size(dict(width=w,height=1024))
        verify()
        sw=p.evaluate('document.documentElement.scrollWidth')
        sizes.append([w,sw])
        if sw>w:errors.append('横向溢出 '+str(w))
    for u in sorted(seen|imgs):
        scheme,netloc,path,query,fragment=urlsplit(u)
        if scheme!='file' or not Path(url2pathname(path)).exists():errors.append('链接失效 '+u)
        if fragment and p.url.split('#')[0]==u.split('#')[0] and not p.locator('#'+fragment).count():errors.append('缺少锚点 '+fragment)
    res={'标题':p.title(),'浏览器':'离线 Chrome '+b.version,'交互次数':tests,'有效原图数量':len(imgs),'链接及图片':len(seen|imgs),'视口与文档宽':sizes,'错误':errors}
    (ev/'pagecheck.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding='utf8')
    print(res,flush=True)
    b.close()
    assert not errors