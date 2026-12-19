"""断网复查高台原帧、双画幅、可见面计数、参考点和窄屏控制。"""
from elements import *
from playwright.sync_api import sync_playwright
from inventory import fixed
def run(folder):
    path=EV/folder
    path.mkdir(exist_ok=False)
    g=read(EV/'DeckTrace.json')
    assert len(g['逐帧'])==288
    errors=[]
    entry=EV/'deck.html'
    assert sha(entry)==read(EV/'deck_page.json')['工程页面']
    cases=[]
    shots=[]
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
        p=b.new_page(offline=True,viewport={'width':1440,'height':990},device_scale_factor=1)
        p.set_default_timeout(90000)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('requestfailed',lambda r:errors.append(r.url))
        p.on('request',lambda r:errors.append(r.url)if r.url.startswith(('http:','https:'))else None)
        p.goto(entry.as_uri(),wait_until='load')
        for a in p.locator('a').all():
            url=a.get_attribute('href')
            assert url and (EV/url.split('#')[0]).is_file(),url
        def inspect(frame,mode):
            row=g['逐帧'][frame-1]
            assert mode in ('标准','宽屏')
            expected=row[mode]
            shown=p.evaluate("""async()=>{
                await document.fonts.ready
                await Promise.all([...document.images].map(i=>i.decode()))
                const photo=document.querySelector('#sourceLink')
                const box=photo.getBoundingClientRect()
                const rings=[...photo.querySelectorAll('.mark')].map(i=>{
                  if(i.hidden)return null
                  let r=i.getBoundingClientRect()
                  return [(r.left+r.width/2-box.left)/box.width,(r.top+r.height/2-box.top)/box.height]
                })
                return {frame:+document.querySelector('#seek').value,source:photo.getAttribute('href'),
                  ghost:document.querySelector('#ghostLink').getAttribute('href'),rings,ratio:box.width/box.height,
                  values:[...document.querySelectorAll('.track b')].map(i=>Number(i.textContent.replaceAll(',',''))),
                  delta:document.documentElement.scrollWidth-innerWidth}
            }""")
            assert shown['frame']==frame and shown['delta']==0,(shown,frame,mode)
            assert abs(shown['ratio']-((20 if mode=='宽屏'else 16)/9))<.001
            assert shown['source']=='../v007/LookBack/%04d.png'%frame
            tail='w'if mode=='宽屏'and '宽屏独立摘要'in row else''
            assert shown['ghost']=='DeckTrace/%04d%s.png'%(frame,tail)
            assert shown['values']==[s['可见']for s in expected.values()][:4]
            peak=0.
            for coord,key in zip(shown['rings'],['出餐点','树冠内点','第二车窗']):
                theory=row['画幅投影'][mode][key]
                if theory is None:assert coord is None
                else:
                    gap=float(np.max(np.abs(np.asarray(theory)-np.asarray(coord))))
                    assert gap<.0003
                    peak=max(peak,gap)
            cases.append([p.viewport_size['width'],frame,mode,peak])
        for w in [1440,980,768,390,344]:
            p.set_viewport_size({'width':w,'height':990})
            for sel,mode in [('standard','标准'),('wide','宽屏')]:
                p.locator('#'+sel).click()
                for n in [1,35,36,37,52,74,75,76,104,166,225,285]:
                    p.locator('[data-stop="'+str(n)+'"]').click()
                    inspect(n,mode)
                    if n==36 and w in [1440,390]:
                        out=path/(sel+str(w)+'.png')
                        p.screenshot(path=str(out),full_page=True)
                        shots.append(out.relative_to(EV).as_posix())
                p.locator('#seek').fill('288')
                inspect(288,mode)
                assert p.locator('#next').is_disabled()
                p.locator('#prev').click()
                inspect(287,mode)
                p.locator('#next').click()
                inspect(288,mode)
                p.locator('#seek').fill('36')
                p.locator('#markers').uncheck()
                assert p.locator('.mark:visible').count()==0
                p.locator('#markers').check()
                inspect(36,mode)
                graph=p.locator('.graph').first
                graph.click()
                assert int(p.locator('#seek').input_value())in [144,145]
                inspect(int(p.locator('#seek').input_value()),mode)
        assert not errors,errors
        result=dict(工程页面=sha(entry),浏览器=b.version,复查次数=len(cases),画幅=['标准','宽屏'],宽度=[1440,980,768,390,344],逐次检查=cases,参考点位置相对画幅最大差=max(r[-1]for r in cases),截图={n:sha(EV/n)for n in shots},错误=errors)
        b.close()
    fixed(EV/'deck_test.json',result)
    print('高台离线交互',len(cases),'最大标记偏差',result['参考点位置相对画幅最大差'],flush=True)
if __name__=='__main__':run(sys.argv[-1])
