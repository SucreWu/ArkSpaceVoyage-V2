"""在独立无头浏览器中断网打开离线查看器，回读真实绘制缓冲。"""
from elements import *
from playwright.sync_api import sync_playwright
import base64
from io import BytesIO
from PIL import Image
def boot(pw,name,software=True):
    args=['--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows']
    if software:args.extend(['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
    b=pw.chromium.launch(channel='chrome',headless=True,args=args)
    p=b.new_page(viewport={'width':1500,'height':1050},offline=True,device_scale_factor=1)
    p.set_default_timeout(90000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:print('浏览器报告',m.type,m.text[:500],flush=True)if m.type=='error'else None)
    p.goto((EV/(name+'.html')).as_uri(),wait_until='load',timeout=90000)
    p.wait_for_function("!!(window.audit?.state.ready||window.lastIssue)")
    if p.evaluate('window.lastIssue||false'):raise RuntimeError(p.evaluate('window.lastIssue'))
    print('本地查看器已载入',p.evaluate("audit.engine"),b.version,flush=True)
    return p,b,errors
def capture(p,dst,settings=None):
    if settings:p.evaluate("cfg=>audit.change(cfg)",settings)
    p.wait_for_function("audit.state.ready && document.getElementById('busy').hidden")
    data=p.evaluate("""()=>{audit.draw();let g=audit.gl;g.finish();return {w:g.drawingBufferWidth,h:g.drawingBufferHeight,raw:g.canvas.toDataURL('image/png'),state:audit.state,err:g.getError(),hashes:audit.verified.size}}""")
    x=base64.b64decode(data.pop('raw').split(',')[1])
    im=Image.open(BytesIO(x))
    assert im.size==(data['w'],data['h']) and not data['err']
    rgb=np.asarray(im)[:,:,:3]
    data['亮度标准差']=round(float(rgb.mean(2).std()),3)
    with dst.open('xb')as f:f.write(x)
    data['摘要']=sha(dst)
    print(dst.name,data['w'],data['h'],data['state']['triangles'],data['亮度标准差'],flush=True)
    return data
if __name__=='__main__':
    name,*seq=sys.argv[1:]
    d=EV/name
    d.mkdir(exist_ok=False)
    with sync_playwright()as pw:
        p,b,err=boot(pw,name)
        p.screenshot(path=str(d/'page.png'),full_page=True)
        for k in seq:
            capture(p,d/(k+'.png'),{'group':k})
        print('脚本异常',err,flush=True)
        b.close()
