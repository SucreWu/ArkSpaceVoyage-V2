"""只检查三层陈列中圆包和长包的中级截面。保留来源、枢轴、托盘与外包围，不动试装包。"""
from elements import *
from scipy.optimize import least_squares
from exchange import work
from channels import inspect_file
from atlas import inspect
from pathlib import Path
from math import sqrt
def unit(v):
    return 2*(v-v.min(0))/np.ptp(v,axis=0)-1
def radial(z):
    r0,z1,r2,z2,r3,angle=z
    return [(r0,-1.),(1.,z1),(r2,z2),(r3,1.)],angle
def shape(v,settings):
    profile,phase=radial(settings)
    q=np.arange(6)*tau/6
    return unit(np.vstack([np.column_stack([r*np.cos(q+phase-i*pi/6),r*np.sin(q+phase-i*pi/6),np.full(6,z)])for i,(r,z)in enumerate(profile)]))*np.ptp(v,axis=0)*.5+.5*(v.min(0)+v.max(0))
def samples(h,n):
    k=np.arange(n)
    phi=(np.arange(h)+.5)*tau/h
    tilt=np.arcsin(2*(k+.5)/n-1)
    a,b=np.meshgrid(phi,tilt)
    return np.stack([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)],axis=-1).reshape(-1,3).T
def support(points,q):return (points@q).max(0)
def fit(ref):
    q=samples(40,24)
    expected=support(ref,q)
    seed=[.52,-.52,.94,.44,.39,.24]
    lower=[.28,-.79,.79,.18,.18,-pi/6]
    upper=[.79,-.16,1.08,.75,.62,pi/6]
    def loss(t):return (support(shape(ref,t),q)-expected)*1000
    best=min([least_squares(loss,seed[:-1]+[a],max_nfev=130,bounds=(lower,upper))for a in (0.,-.26,.26)],key=lambda r:r.cost)
    return np.round(best.x,6).tolist()
def difference(ref,original,test):
    probes=samples(83,47)
    base=support(ref,probes)
    def delta(v):
        d=abs(support(v,probes)-base)*1000
        return dict(平均毫米=float(d.mean()),第95百分位毫米=float(np.percentile(d,95)),最远毫米=float(d.max()))
    return dict(方向数=len(base),初始=delta(original),候选=delta(test))
def smooth_normals(points):
    # 从低到高四道轮廓按剖面弦长分配法线。顶、底沿的垂直法向和侧向过渡共用一个截面。
    half=np.ptp(points,axis=0)/2
    v=unit(points)
    ring=v.reshape(4,6,3)
    profile=np.stack([np.linalg.norm(ring[:,:,:2],axis=-1).mean(1),ring[:,:,2].mean(1)],axis=1)
    ext=np.vstack(([0.,-1.],profile,[0.,1.]))
    d=norm(np.diff(ext,axis=0))
    arc=norm(d[1:]+d[:-1])
    outward=norm(ring[:,:,:2])
    normal=np.zeros_like(ring)
    normal[:,:,:2]=outward*arc[:,None,1:2]
    normal[:,:,2]=-arc[:,None,0]
    return norm(normal.reshape(-1,3)/half).astype(np.float32)
def make(key,level,dst,smoothed):
    base=SRC/'Set'
    item='SM_SC_Tray_'+key
    before=base/(item+'_L1.npz')
    master=base/(item+'_L0.npz')
    meta,source=load_bundle(before)
    high,exact=load_bundle(master)
    assert meta['instances']==high['instances']and meta['origin']==high['origin']
    model=Bundle(meta['key'],meta['group'],meta['origin'],meta['description'],meta['collision'],meta['motion'],meta['instances'])
    evidence=dict(原件=sha(before),参照=sha(master),零件={},级别=level,法线='剖面切向'if smoothed else'保留原软硬边规则')
    for j,((part,data),(precise,high_data))in enumerate(zip(source,exact)):
        assert part['name']==precise['name']
        if part['mat']!='toast':
            model.components.append((part,data))
            continue
        ref=high_data['v'].astype(np.float64)
        prev=data['v'].astype(np.float64)
        settings=fit(ref)
        profile,_=radial(settings)
        lathe(model,part['name'],model.origin,profile,6,'toast')
        result=model.components[-1][1]
        result['v']=shape(prev,settings).astype(np.float32)
        trial=result['v'].astype(np.float64)
        assert np.max(abs(np.array(limits(trial))-np.array(limits(prev))))<1.e-7
        assert len(result['f'])==44 and len(data['f'])==38
        assert sum(inspect(trial,result['f']))==0
        q=unit(trial)
        i=j-2
        shade=.96-.17*abs(q[:,2])-.06*i
        if key=='Roll':shade-=.2*(q[:,2]>.45)+.105*np.sin(q[:,0]*pi*2.7)**2
        else:shade-=.28*(q[:,2]>.5)+.08*np.cos(q[:,1]*4)
        shade=np.clip(shade,.18,1.)
        result['rgba']=np.stack([np.sqrt(shade),shade**1.43,shade**1.64,np.ones(len(q))],axis=1).astype(np.float32)
        if smoothed:result['normal']=smooth_normals(trial)
        error=difference(ref,prev,trial)
        evidence['零件'][part['name']]=dict(截面=profile,首圈相位弧度=settings[-1],轮廓=error)
        print(key,i,'投影边缘平均偏差毫米',*[round(error[k]['平均毫米'],3)for k in ('初始','候选')],flush=True)
    evidence['面数']=model.save(dst,level)
    assert len(evidence['零件'])==3
    return evidence
def compile_choice(tag,kind):
    path=EV/tag
    src=SRC/(tag+'_Input')
    assert kind in ('shape','normal')
    assert not(path.exists()or src.exists()or(EV/(tag+'.json')).exists())
    src.mkdir()
    path.mkdir()
    results={k:make(k,1,src,kind=='normal')for k in ('Bun','Roll')}
    build=work(src,path,None)
    assert len(build)==2
    records=[inspect_file(p,path)for p in sorted((path/'Meshes').rglob('*.glb'))]
    for f in records:
        assert f['UV1内部相交对数']==f['共位重复面数']==0
        for v in f['直接检查']:
            assert not any(v['UV退化数'])and v['几何与法线反向数']==v['UV1越界点数']==v['三角面退化']==0
    doc=dict(任务='只保留原包内两个托盘的 L1 对照。主版本不替换。原截面有三道七边环，本次四道六边环。每个面包由 38 面改为 44 面。轮廓按同包 L0 的几何支持函数拟合，保持自身外包围和原接触高度。',指出='拟合使用 960 个均匀方位，另外以 3901 个方向重查支撑距离。距离不等同屏幕像素或视觉质量。',控制=kind,成品=results,逐件=records,新件相对原增量=sum(3*(44-38)*k for k in (1,3)),试装折算=19916+72)
    rec(EV/(tag+'.json'),doc)
if __name__=='__main__':compile_choice(*sys.argv[1:])
