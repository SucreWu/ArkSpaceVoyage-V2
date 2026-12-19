"""逐级、逐机位检查离线查看器，并用真实软件后端留存交互和时间记录。"""
from webchrome import *
import time,statistics
def audit(name,folder):
    root=EV/folder
    root.mkdir(exist_ok=False)
    pictures={}
    checks=[]
    with sync_playwright()as pw:
        p,b,errors=boot(pw,name)
        p.set_default_timeout(120000)
        def goto(**cfg):
            assert p.evaluate("cfg=>audit.change(cfg)",cfg)
            assert p.evaluate("audit.state.ready && !window.lastIssue")
        def shot(k,**cfg):
            state=capture(p,root/(k+'.png'),cfg)
            assert state['亮度标准差']>3
            assert state['w']==(1440 if state['state']['wide']else 1152)
            assert state['h']==648
            pictures[k]=state
        def check(condition):
            if not p.evaluate(condition):raise RuntimeError('交互未生效 '+condition)
            checks.append(condition)
        def click(id):
            p.locator(id).click(timeout=120000)
            p.wait_for_function("audit.state.ready && document.getElementById('busy').hidden")
        def screen(tag):
            p.screenshot(path=str(root/(tag+'.png')),full_page=True,timeout=120000)
        info=p.evaluate("""()=>{let g=audit.gl;return {engine:audit.engine,version:g.getParameter(g.VERSION),samples:g.getParameter(g.SAMPLES),maxTexture:g.getParameter(g.MAX_TEXTURE_SIZE),antiAlias:g.getContextAttributes().antialias}}""")
        sizes=[]
        for width in [1500,1024,768,390,360]:
            p.set_viewport_size(dict(width=width,height=1024))
            sw=p.evaluate('document.documentElement.scrollWidth')
            h=p.evaluate('document.documentElement.scrollHeight')
            sizes.append([width,sw,h])
            if width in (1500,390):screen('Page'+str(width))
        p.set_viewport_size(dict(width=1500,height=1100))
        shot('Kiosk')
        click('#ratio [data-value="true"]')
        check("audit.gl.drawingBufferWidth===1440&&audit.state.wide")
        shot('KioskWide')
        click('#ratio [data-value="false"]')
        click('#glass')
        check('!audit.state.glass')
        click('#glass')
        click('#shadows')
        check('!audit.state.shadow')
        shot('KioskShadowOff')
        click('#shadows')
        click('#warm')
        check('!audit.state.warm')
        shot('KioskWarmOff')
        click('#warm')
        click('#align')
        check('audit.state.cam===5')
        shot('Service')
        p.locator('#slider').fill('100')
        check('audit.state.pos===100')
        shot('ServiceClosed')
        click('#rest')
        check('audit.state.pos===0')
        p.locator('#action').select_option('11')
        check('audit.state.operation===11&&audit.state.cam===8')
        shot('Coffee')
        shot('CoffeeOut',pos=95)
        # 13 组单件动作每组各看起点和终点。以读回像素变化排查按钮绑定错误。
        actions=[]
        for ix in range(13):
            p.locator('#action').select_option(str(ix))
            p.wait_for_function("k=>audit.state.ready&&audit.state.operation===k",arg=ix)
            diff=p.evaluate("""async()=>{let v=audit.gl,w=v.drawingBufferWidth,h=v.drawingBufferHeight
             function px(){let arr=new Uint8Array(w*h*4);v.readPixels(0,0,w,h,v.RGBA,v.UNSIGNED_BYTE,arr);return arr}
             await audit.change({pos:0});let a=px();await audit.change({pos:100});let b=px();let changed=0;
             for(let j=0;j<a.length;j+=4)if(Math.abs(a[j]-b[j])+Math.abs(a[j+1]-b[j+1])+Math.abs(a[j+2]-b[j+2])>9)changed++
             return changed}""")
            actions.append([ix,p.locator('#action option:checked').inner_text(),diff])
            if ix in [1,5,9,12]:shot('Move'+str(ix))
        shot('CaseOn',cam=2,operation=0,pos=0)
        shot('CaseOff',glass=False)
        shot('D',cam=1,glass=True)
        shot('DWide',wide=True)
        shot('H',cam=4,wide=False)
        shot('KioskWire',cam=0,mode=4)
        shot('KioskUV',mode=3)
        shot('KioskNorm',mode=2)
        shot('KioskUnlit',mode=1)
        shot('KioskRGBA',mode=5)
        for k in ['Kiosk','Home','Guard','Tree']:
            for i in range(3):
                if k=='Kiosk' and i==0:continue
                shot(k+('_L'+str(i)if i else ''),group=k,level=i,cam=0,pos=0,mode=0)
            if k=='Home':
                shot('J',level=0,cam=1)
                shot('JClosed',pos=100)
                shot('JStep',cam=2,pos=0)
                shot('JWide',wide=True,cam=1)
                shot('Jamb',cam=3,wide=False)
            if k=='Guard':
                shot('End',level=0,cam=1)
                shot('EndClear',glass=False)
            if k=='Tree':
                shot('Bare',level=0,leaves=False)
                shot('Seat',cam=1,leaves=True)
                shot('TreeWide',cam=0,wide=True)
                goto(wide=False)
        click('#assets [data-value="Measure"]')
        check('audit.state.group==="Measure"')
        shot('Measure')
        shot('Normal',cam=1)
        shot('Turn',cam=2)
        click('#assets [data-value="Wave"]')
        check('audit.state.group==="Wave"&&audit.state.pos===52')
        shot('Wave')
        shot('Solid',glass=False)
        shot('Mask',mode=5,glass=True)
        shot('Profile',mode=0,cam=3)
        shot('Lip',cam=1)
        shot('NearSeam',cam=2,edge=True,other=2)
        screen('Inspect')
        for u in range(3):
            for v in range(3):
                shot('Pair'+str(u)+str(v),cam=2,level=u,other=v,edge=False,pos=52)
        for f in [1,52,144,238,288]:shot('Phase'+str(f),cam=2,level=0,other=2,edge=False,pos=f)
        click('#other [data-value="1"]')
        check('audit.state.other===1')
        click('#levels [data-value="2"]')
        check('audit.state.level===2')
        click('#edge')
        check('audit.state.edge')
        click('#rest')
        check('audit.state.pos===52')
        # 实际触发一次播放至末帧。不将浏览器调度频率等同于 24 fps 成片。
        start=time.perf_counter()
        click('#motion')
        p.wait_for_function("audit.state.pos===288&&document.getElementById('motion').textContent==='播放'",timeout=90000)
        elapsed=round(time.perf_counter()-start,3)
        box=p.locator('#view').bounding_box()
        x=box['x']+box['width']*.5;y=box['y']+box['height']*.5
        p.mouse.move(x,y)
        p.mouse.down()
        p.mouse.move(x-40,y+18,steps=3)
        p.mouse.up()
        check('audit.state.manual')
        click('#reset')
        check('!audit.state.manual')
        keys=p.evaluate("Array.from(audit.verified)")
        assert set(keys)=={sha(x)for x in (BIN/'Meshes').rglob('*.glb')}
        result={'文件':name+'.html','页面摘要':sha(EV/(name+'.html')),'库摘要':sha(EV/'library.js'),'浏览器':b.version,'环境':info,'视口宽与文档宽高':sizes,'机位截图':pictures,'交互断言':checks,'行程起终像素变化':actions,'相位播放到末帧秒':elapsed,'校验散列':sorted(keys),'错误':errors,'边界':'当前机器上的桌面无头 Chrome，离线 WebGL 2，软件后端。各截图直接读绘制缓冲。幕布只作承影面，不是游戏地图。'}
        b.close()
    rec(EV/(folder+'.json'),result)
    print('已回读',len(keys),'份，图像',len(pictures),'交互',len(checks),'异常',errors,'各动作像素',actions,'文档尺寸',sizes,flush=True)
    assert not errors and all(width>=sw for width,sw,h in sizes) and min(q[-1]for q in actions)>0
if __name__=='__main__':audit(*sys.argv[1:])
