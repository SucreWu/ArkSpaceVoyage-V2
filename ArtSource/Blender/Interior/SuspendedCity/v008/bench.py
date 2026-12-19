"""同一离线页面对同一组试件复测开关差异。同步等待一像素读回，不将桌面结果外推至移动端。"""
from webchrome import *
import time,platform
from datetime import datetime
measure="""settings=>{
 const {gl,state,draw}=audit,px=new Uint8Array(4)
 const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
 function one(point){
   if(state.group==='Wave')state.pos=point
   if(settings.fresh)shadowDirty=true
   const begin=performance.now()
   draw()
   gl.readPixels(w>>1,h>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px)
   return performance.now()-begin
 }
 const pre=settings.range.slice(0,4).map(one)
 const samples=settings.range.map(one)
 const err=gl.getError()
 if(err)throw Error('图形接口返回错误 '+err)
 return {w,h,pre,samples,tri:state.triangles,eye:state.eye}
}"""
def run():
    dest=EV/'bench.json'
    if dest.exists():raise FileExistsError(dest)
    with sync_playwright()as pw:
        p,b,err=boot(pw,'viewer')
        p.set_default_timeout(180000)
        host=p.evaluate("""()=>{const g=audit.gl;return {engine:audit.engine,threads:navigator.hardwareConcurrency,api:g.getParameter(g.VERSION),fsaa:g.getParameter(g.SAMPLES),timer:!!g.getExtension('EXT_disjoint_timer_query_webgl2')}}""")
        result=dict(时间=datetime.now().isoformat(timespec='seconds'),系统=platform.platform(),本机=host,浏览器=b.version,页面=sha(EV/'viewer.html'),库=sha(EV/'library.js'),方法='本机桌面离线 WebGL 2。组内切换次序为开、关、关、开。每批先预热 4 次不计，再从同一机位绘制 24 次。计时覆盖画面提交到中心单像素同步读回，含主线程、驱动和同步等待。动画取均匀分布在 1 至 288 的 24 个样本。阴影重绘组每帧刷新投影，阴影缓存组复用静态投影。非纯 GPU 帧耗，不含资源载入与页面合成，不代表玩家帧率。',覆盖口径='另在固定时刻对两组原幅 8 位颜色逐像素比较，任一通道变化超过 3 个级次计入。差异占比表示开关引起的画面变化，不是透明层叠绘次数。',分组=[])
        ranges=np.linspace(1,288,24).round().astype(int).tolist()
        destdir=EV/'Timing'
        destdir.mkdir(exist_ok=False)
        def change(row):
            assert p.evaluate("cfg=>audit.change(cfg)",row)
        plans=[('Wave','浪沿透光','Wave',0,'glass',False,False),('Wide','浪沿透光宽屏','Wave',0,'glass',False,True),('Case','陈列玻璃','Kiosk',2,'glass',False,False),('Shadow','出餐口动态投影','Kiosk',1,'shadow',True,False),('Reuse','出餐口缓存投影','Kiosk',1,'shadow',False,False),('Leaves','树冠叶片及投影','Tree',0,'leaves',True,False)]
        for key,desc,group,cam,which,dirty,wide in plans:
            base=dict(group=group,cam=cam,level=0,other=0,reset=True,glass=True,leaves=True,shadow=True,wide=wide,pos=52 if group=='Wave'else 0)
            data={True:[],False:[]}
            record=dict(题名=desc,名称=key,开关=which,配置=base,每次重绘投影=dirty,批次=[])
            for i,on in enumerate([True,False,False,True]):
                opt={**base,which:on}
                change(opt)
                if i<2:
                    name=key+('On'if on else 'Off')+'.png'
                    shot=capture(p,destdir/name)
                    if on:record['开图']=shot
                    else:record['关图']=shot
                v=p.evaluate(measure,dict(range=ranges,fresh=dirty))
                assert v['h']==648 and v['w']==(1440 if wide else 1152)
                record['批次'].append(dict(开启=on,逐次=v))
                data[on]+=v['samples']
            def img(n):return np.asarray(Image.open(destdir/(key+n+'.png')).convert('RGB'),np.int16)
            diff=np.abs(img('On')-img('Off')).max(axis=2)
            changed=int(np.count_nonzero(diff>3))
            assert changed>0
            record.update(差异像素数=changed,变化占比=round(changed/diff.size,6))
            for on,k in [(True,'开'),(False,'关')]:
                samples=np.array(data[on])
                assert samples.size==48 and np.all(samples>0)
                record[k]=dict(样本量=48,中位毫秒=round(float(np.median(samples)),3),P95毫秒=round(float(np.percentile(samples,95)),3),最大毫秒=round(float(samples.max()),3))
            result['分组'].append(record)
            print(desc,'改动像素',changed,record['开'],record['关'],flush=True)
        assert not err
        b.close()
    result['完成']=datetime.now().isoformat(timespec='seconds')
    rec(dest,result)
if __name__=='__main__':run()