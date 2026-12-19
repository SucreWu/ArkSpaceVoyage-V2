"""同一份模型锁定观察点，实际缩小本地 WebGL 纹理并读回桌面绘制缓冲。"""
from webchrome import *
def delta(first,second):
    rgb=lambda f:np.asarray(Image.open(f).convert('RGB'),np.int16)
    d=np.abs(rgb(first)-rgb(second))
    x=d.max(2)
    y,z=x.shape
    i,j=40,48
    data=x[:y//i*i,:z//j*j].reshape(y//i,i,z//j,j).mean((1,3))
    a,b=map(int,np.unravel_index(data.argmax(),data.shape))
    return dict(同位置RGB平均绝对差=round(float(d.mean()),5),单通道差超8的像素=int((x>8).sum()),单通道差超24的像素=int((x>24).sum()),最显著块左上XY=[b*j,a*i],该块像素均差=round(float(data[a,b]),3))
def shoot(folder):
    root=EV/folder
    root.mkdir(exist_ok=False)
    scenes={'Kiosk':{'Kiosk':0,'D':1,'Counter':2,'Press':3,'H':4},'Guard':{'Guard':0,'End':1},'Tree':{'Tree':0,'Seat':1,'Crown':2},'Home':{'Home':0,'J':1,'Jamb':3}}
    result={'方法':'同一 GLB 与统一着色，首级网格。先载入完整贴图，读出所选缩略级，再用对应尺寸重新分配 GPU 纹理并重建整条缩略链。表中只计 RGBA8 纹理内容，按纹理名共享。本地换图峰值、渲染缓冲、驱动开销、引擎与手机内存均未测。', '像素口径':'全画幅逐像素取 RGB 三通道的最大绝对差，与同机位原尺寸对比。最显著块在不重叠的 48×40 像素格中按均差选取，底边不完整的格不参与选区。', '页面':sha(EV/'study.html'),'库':sha(EV/'library.js'),'纹理':{},'画面':{},'视口':[]}
    with sync_playwright()as pw:
        p,b,e=boot(pw,'study')
        result['环境']=[b.version,p.evaluate('audit.engine')]
        p.set_default_timeout(120000)
        for width in (390,768,1024,1500):
            p.set_viewport_size(dict(width=width,height=1030))
            w=p.evaluate('document.documentElement.scrollWidth')
            assert w<=width
            result['视口'].append([width,w])
            if width in (390,1500):p.screenshot(path=str(root/('Page'+str(width)+'.png')),full_page=True)
        for group,angles in scenes.items():
            for k in [0,1,2,3]:
                if group=='Kiosk':
                    p.locator('#mip').select_option(str(k))
                    p.wait_for_function("k=>audit.state.mip===k&&audit.state.ready",arg=k)
                else:
                    assert p.evaluate('cfg=>audit.change(cfg)',dict(group=group,mip=k))
                assert p.evaluate("!window.lastIssue")
                tex=p.evaluate("audit.budget()")
                assert tex and len({t['name']for t in tex})==len(tex)
                result['纹理'][group+str(k)]=dict(字节=sum(t['resident']for t in tex),逐张=tex)
                for label,cam in angles.items():
                    tag=label+str(k)
                    path=root/(tag+'.png')
                    shot=capture(p,path,dict(cam=cam))
                    assert shot['state']['level']==0 and shot['state']['mip']==k and shot['state']['group']==group and shot['亮度标准差']>3
                    if k:
                        other=result['画面'][label+'0']
                        assert np.max(np.abs(np.array(shot['state']['eye'])-np.array(other['state']['eye'])))<1.e-8
                        shot['差异']=delta(root/(label+'0.png'),path)
                    elif label in ('Kiosk','Guard','Tree','D','H','Seat','J','Home','End','Jamb'):
                        shot['重开对照']=delta(EV/'Web'/(label+'.png'),path)
                    result['画面'][tag]=shot
        p.evaluate("audit.change({group:'Wave'})")
        assert p.locator('#mip').is_disabled()
        assert p.evaluate("audit.change({group:'Measure',mip:0})")
        assert p.locator('#mip').is_enabled()
        assert not e
        result['页面异常']=e
        b.close()
    rec(EV/'mip.json',result)
    for g in scenes:
        print(g,[result['纹理'][g+str(k)]['字节']for k in range(4)])
        for a in scenes[g]:
            print(a,[result['画面'][a+str(k)]['差异']['单通道差超24的像素']for k in [1,2,3]])
if __name__=='__main__':shoot('Mip')