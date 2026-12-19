"""跨主浪共边验算实际 GLB。相位与 v007 的线性形态键一致，不依赖分块原点。"""
from decode import *
def factors(frames):
    f=np.array(sorted({*range(1,289,3),52,288}))
    th=(f-52)*tau/24
    out=[]
    for t in (9.7,5.1):
        out.extend([np.interp(frames,f,np.sin(th/t)),np.interp(frames,f,np.cos(th/t)-1)])
    return np.stack(out,axis=-1)
def basis(wpos,weight):
    x,y,z=wpos.T
    a=.157*x+.214*y+.049*z+.71*np.sin(y*.107)
    b=.482*x-.29*y+.25*np.sin(.29*y-.07*x)
    co=np.cos(a);si=np.sin(a);cb=np.cos(b);sb=np.sin(b)
    values=np.array([[.115*co,.037*co,.174*si],[.115*si,.037*si,-.174*co],[-.031*sb,.029*sb,.059*cb],[.031*cb,-.029*cb,.059*sb]])
    return values.transpose(0,2,1)*weight[None,:,None]
def envelope(p,base):
    # 两个周期分别用正交基的振幅作上下界。线性插值的轨迹始终落在这个凸包内。
    center=p-base[1]-base[3]
    span=np.hypot(base[0],base[1])+np.hypot(base[2],base[3])
    return np.array([(center-span).min(axis=0),(center+span).max(axis=0)])
def displacement(p,base,coefs):
    return p[None,:,:]+(coefs@base.reshape(4,-1)).reshape(len(coefs),-1,3)
def normalize(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def seam_motion(raw,coefs):
    p=raw['POSITION']
    n=raw['NORMAL']
    t=raw['TANGENT'][:,:3]
    u=np.cross(n,t)
    r=raw['COLOR_0'][:,0]
    # s=0 位移权重处于平台区，法切向差分取同一世界空间方向，与 LOD 三角形大小无关。
    def shift(q):return displacement(q,basis(q,r),coefs)
    a=normalize(shift(p+t*.01)-shift(p-t*.01))
    b=normalize(shift(p+u*.01)-shift(p-u*.01))
    return shift(p),normalize(np.cross(a,b)),a
def inspect_side(path,coefs):
    meta=read(path.with_suffix('.json'))
    assert meta['sha256']==sha(path)
    doc,prims,imgs=read_glb(path)
    a,idx=prims[0]
    assert len(prims)==1 and doc['materials'][0]['doubleSided']
    at=np.asarray(meta['instances'][0]['translation'])
    pos=a['POSITION'].astype(np.float64)+at
    uv=a['TEXCOORD_1']
    keep=np.flatnonzero(np.abs(uv[:,1]-.5)<1e-6)
    keep=keep[np.argsort(uv[keep,0])]
    edge_pairs=set()
    for x,y in np.concatenate([idx[:,[0,1]],idx[:,[1,2]],idx[:,[2,0]]],axis=0):
        edge_pairs.add((min(int(x),int(y)),max(int(x),int(y))))
    actual=sum((min(x,y),max(x,y)) in edge_pairs for x,y in zip(keep[:-1],keep[1:]))
    assert len(keep)==102 and actual==len(keep)-1
    raw={k:v[keep].astype(np.float64)for k,v in a.items()}
    raw['POSITION']=pos[keep]
    assert np.max(raw['COLOR_0'][:,1])>.99 and np.min(raw['COLOR_0'][:,0])>.9999
    base=basis(pos,a['COLOR_0'][:,0])
    bounds=envelope(pos,base)
    sample=np.array([[np.inf]*3,[-np.inf]*3])
    peak=0;turn=0
    ref=normalize(np.cross(pos[idx[:,1]]-pos[idx[:,0]],pos[idx[:,2]]-pos[idx[:,0]]))
    # 分批逐帧检查实际位移后的包围盒和三角划分，不只抽共边上的点。
    for j in range(0,len(coefs),8):
        z=displacement(pos,base,coefs[j:j+8])
        sample[0]=np.minimum(sample[0],z.min((0,1)))
        sample[1]=np.maximum(sample[1],z.max((0,1)))
        peak=max(peak,float(np.linalg.norm(z-pos[None],axis=-1).max()))
        left=z[:,idx[:,1]]-z[:,idx[:,0]]
        right=z[:,idx[:,2]]-z[:,idx[:,0]]
        turn+=int(np.sum(np.einsum('ijk,jk->ij',np.cross(left,right),ref)<=0))
    assert np.all(sample[0]>=bounds[0]-1e-7) and np.all(sample[1]<=bounds[1]+1e-7)
    model={'文件':meta['uri'],'摘要':sha(path),'级别':meta['lod'],'顶点':len(pos),'索引边':int(actual),'三角面':len(idx),'翻面帧面数':turn,'静态世界盒米':limits(pos),'采样世界盒米':sample.tolist(),'连续保守世界盒米':bounds.tolist(),'连续保守局部盒米':(bounds-at).tolist(),'最大采样位移米':peak}
    return model,raw,seam_motion(raw,coefs)
def run(folder,out):
    f=np.arange(1,289)
    phases=factors(f)
    assert abs(phases[51]).max()<1e-12
    table={};items=[]
    for path in sorted((folder/'Meshes').rglob('*Wave*.glb')):
        model,raw,anim=inspect_side(path,phases)
        table[('Near'if 'Near'in path.name else 'Far',model['级别'])]=(raw,anim)
        items.append(model)
    assert len(items)==6
    result=[];reference,live=table['Near',0]
    for i in range(3):
        for j in range(3):
            a,x=table['Near',i]
            b,y=table['Far',j]
            dif={k:float(np.max(np.abs(a[k]-b[k])))for k in a}
            measures=[float(np.linalg.norm(p-q,axis=2).max()) for p,q in zip(x,y)]
            assert max(dif.values())<.00001 and max(measures)<.00001
            result.append({'近端':i,'远端':j,'逐通道最大差':dif,'动态最大裂缝米':measures[0],'动态法线向量差':measures[1],'动态切线向量差':measures[2]})
    shifted=float(np.max(np.linalg.norm(np.diff(live[0],axis=0),axis=-1)))
    obj={'单位':'米，世界 XYZ。保守盒按两个行波分别取绝对包络，包含三个帧间的线性插值。','采样帧':len(f),'每组共边点数':len(reference['POSITION']),'每组共边线段':101,'比较次数':len(result)*len(f)*len(reference['POSITION']),'口径':'位置及各通道从真实 GLB 解码。共边的动态标架按世界坐标作 1 厘米中心差分，不在两端分开重算法线。终端材质与相位仍须单独复测。','对照实验':'若远片故意延后一帧，计算相邻帧共边最大间隙。仅为灵敏度检查，没有写入实际资产。','一帧错位最大差米':shifted,'明细':items,'组合':result,'插值系数':phases.tolist()}
    print('检查',len(result),'组',obj['比较次数'],'点帧。最大位移',max(r['最大采样位移米']for r in items),'反向',sum(r['翻面帧面数']for r in items),'延后一帧',shifted,flush=True)
    rec(EV/(out+'.json'),obj)
if __name__=='__main__':
    name,tag=sys.argv[1:]
    run(BIN if name=='Final'else EV/name,tag)
