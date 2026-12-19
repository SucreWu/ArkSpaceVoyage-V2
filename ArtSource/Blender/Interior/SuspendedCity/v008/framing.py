"""逐像素检查实际网格遮挡，透明层独立登记。用同水平视场的原尺度样本核对宽屏裁切。"""
from elements import *
from numba import njit
from PIL import Image
from math import ceil,floor
labels=['背景','其他','亭体','主树木质','主树叶片','树池','栏板支承','列车上体','车裙与底板','转向架','轨道','海体','浪沿','纸袋','店员捏口','顾客托底','顾客扶侧','顾客其余','店员其余','住宅','保留','树梢','保留层','栏板玻璃','亭玻璃','舷玻璃','住宅玻璃']
colors=['0a1720','1d3441','496675','ba7654','6dab64','426655','617887','e3d5b3','fdbb57','e88449','897477','17566c','70e2da','f0bb55','e2806b','5fd1bd','bda1df','335566','988477','516877','000000','c3f395','000000','68828a','8eb5bd','3f6997','7496a6']
targets={'树梢':(21,),'主树':(3,4,21),'车体':(7,8,9),'车裙与底板':(8,),'转向架':(9,),'浪沿':(12,),'纸袋':(13,),'店员捏口':(14,),'顾客托底':(15,),'顾客扶侧':(16,),'高台支承':(6,),'亭体':(2,),'住宅':(19,)}
def bits():
    mask=np.zeros(27,dtype=np.uint16)
    for j,g in enumerate(targets.values()):
        for i in g:mask[i]|=1<<j
    return mask
@njit
def inside(g,u,v):
    # 叶卡按原图双线性、0.48 阈值采样，不在这里模拟驱动的导数选级。
    h,w=g.shape
    x=max(0.,min(w-1.,u*w-.5));y=max(0.,min(h-1.,(1-v)*h-.5))
    i=int(x);j=int(y);i1=min(w-1,i+1);j1=min(h-1,j+1)
    a=x-i;b=y-j
    return ((1-a)*g[j,i]+a*g[j,i1])*(1-b)+((1-a)*g[j1,i]+a*g[j1,i1])*b>=.48*255
@njit
def project(p,c,codes,w,h,k,near,far,leaf,flag):
    zbuf=np.zeros((h,w),np.float32)
    film=np.zeros((h,w),np.float32)
    face=np.zeros((h,w),np.uint8)
    pane=np.zeros((h,w),np.uint8)
    footprint=np.zeros((h,w),np.uint16)
    a=np.empty((3,6),np.float64)
    t=np.empty((4,6),np.float64)
    multiple=0
    for row in range(len(p)):
        group=codes[row]//4;mode=codes[row]%4
        for i in range(3):
            x=p[row,i,0]-c[0,3];y=p[row,i,1]-c[1,3];z=p[row,i,2]-c[2,3]
            a[i,0]=(x*c[0,0]+y*c[1,0]+z*c[2,0])*k*w
            a[i,1]=-(x*c[0,1]+y*c[1,1]+z*c[2,1])*k*w
            a[i,2]=-(x*c[0,2]+y*c[1,2]+z*c[2,2])
            a[i,3]=p[row,i,3];a[i,4]=p[row,i,4];a[i,5]=p[row,i,2]
        if max(a[0,2],a[1,2],a[2,2])<near or min(a[0,2],a[1,2],a[2,2])>far:continue
        n=0
        for i in range(3):
            j=(i+1)%3
            b=a[i,2]>=near;d=a[j,2]>=near
            if b:
                for f in range(6):t[n,f]=a[i,f]
                n+=1
            if b!=d:
                multiple+=1
                ratio=(near-a[i,2])/(a[j,2]-a[i,2])
                for f in range(6):t[n,f]=a[i,f]+(a[j,f]-a[i,f])*ratio
                n+=1
        for i in range(n):
            q=1/t[i,2]
            t[i,0]=t[i,0]*q+w*.5-.5
            t[i,1]=t[i,1]*q+h*.5-.5
            t[i,2]=q
            t[i,3]*=q;t[i,4]*=q;t[i,5]*=q
        for i in range(1,n-1):
            j=i+1
            x0=t[0,0];y0=t[0,1];x1=t[i,0];y1=t[i,1];x2=t[j,0];y2=t[j,1]
            xlo=max(0,ceil(min(x0,x1,x2)));xhi=min(w-1,floor(max(x0,x1,x2)))
            ylo=max(0,ceil(min(y0,y1,y2)));yhi=min(h-1,floor(max(y0,y1,y2)))
            if xlo>xhi or ylo>yhi:continue
            det=(x1-x0)*(y2-y0)-(y1-y0)*(x2-x0)
            if abs(det)<1.e-10:continue
            ax=(y2-y0)/det;bx=-(x2-x0)/det
            ay=-(y1-y0)/det;by=(x1-x0)/det
            for y in range(ylo,yhi+1):
                sy=(y-y0)
                for x in range(xlo,xhi+1):
                    sx=x-x0
                    r=ax*sx+bx*sy;s=ay*sx+by*sy
                    o=1.-r-s
                    if min(r,s,o)<-1.e-8:continue
                    q=(t[0,2]*o+t[i,2]*r+t[j,2]*s)
                    if q<1/far:continue
                    sub=group
                    if mode:
                        u=(t[0,3]*o+t[i,3]*r+t[j,3]*s)/q
                        if mode==1:
                            v=(t[0,4]*o+t[i,4]*r+t[j,4]*s)/q
                            if not inside(leaf,u,v):continue
                        elif mode==3:
                            # 专用台面区域仅用于高台复看。插值世界 Y 和高度，分出交接开口内的水平面。
                            if 15.5<=u<=16.95 and (t[0,5]*o+t[i,5]*r+t[j,5]*s)>=.9999*q:sub=20
                        elif u>=.35:sub=12
                    if group==4 and (t[0,5]*o+t[i,5]*r+t[j,5]*s)>=11.35*q:sub=21
                    if group>=23:
                        if q>film[y,x]:film[y,x]=q;pane[y,x]=group
                    else:
                        footprint[y,x]|=flag[sub]
                        if q>zbuf[y,x]:zbuf[y,x]=q;face[y,x]=sub
    for u in range(h):
        for v in range(w):
            if film[u,v]<=zbuf[u,v]:pane[u,v]=0
    return face,pane,footprint,multiple
def count(a):
    t=np.bincount(a.ravel(),minlength=len(labels))
    return {labels[i]:int(v)for i,v in enumerate(t)if v and i}
def measure(face,pane,footprint,wide):
    n=len(face)
    h=1080
    off=(n-h)//2
    crop=slice(off,off+h)
    sample=face[crop]
    glass=pane[crop]
    allrows=footprint[crop]
    result=dict(可见分类=count(sample),最近透明层=count(glass),项目={})
    markup=bits()[face]
    for j,(name,classes)in enumerate(targets.items()):
        k=1<<j
        target=(allrows&k)!=0
        visible=(markup&k)!=0
        normal=visible[crop]
        y,x=np.where(normal)
        held=len(x)
        if not held and not target.any() and not visible.any():continue
        peers=np.bincount(sample[target&~normal].ravel(),minlength=len(labels))
        first=[[labels[t],int(peers[t])] for t in np.argsort(-peers)[:4]if peers[t]]
        r=dict(单独入画像素=int(target.sum()),可见像素=held,首层玻璃=count(glass[normal]),主要遮挡=first)
        if wide:
            r['等宽16比9可见像素']=int(visible.sum())
            r['画外上端']=int(visible[:off].sum())
            r['画外下端']=int(visible[off+h:].sum())
        if held:r['左上及右下像素']=[int(x.min()),int(y.min()),int(x.max()),int(y.max())]
        result['项目'][name]=r
    return result
def run(folder,tag):
    src=EV/folder
    d=read(src/'source.json')
    assert d['母版']==sha(PREV)and d['回读']==sha(SRC/'SC_Exchange.blend')
    alpha=BIN/'Textures/T_SC_Leaf_RGBA.png'
    assert d['叶片遮罩']==sha(alpha)
    leaf=np.array(Image.open(alpha).convert('RGBA'))[:,:,3].copy()
    out=EV/tag
    out.mkdir(exist_ok=False)
    records={'说明':'按第 52 帧 Blender 求值的世界三角形和实际相机投到像素中心。透明玻璃单列，穿过玻璃计实体最近一层。叶片取原幅透明度双线性采样，阈值 0.48。树梢指 Z ≥ 11.35 米的叶片。浪沿取 Edge ≥ 0.35。主要遮挡是单组投影内首次遇到的其他实体。主树指叶片及木质部分，车体含底板、裙板及转向架。','对照':'每格地图为带调色表的分类图，索引即类别。透明层另记，未加入透射损失、景深、雾、投影、边缘抗锯齿与导数选级。零像素不能直接判定几何不存在。分类图仅供定位，不能替代实际受光图。','画幅':'水平视场 88°，锁定相同世界矩阵。1920×1080 按实幅采样。2400×1080 先算同宽的 2400×1350，再按中心去掉上下各 135 行，直接统计宽屏的额外损失。等宽对照与原幅不直接相减。','原始数据':sha(src/'source.json'),'脚本':sha(Path(__file__)),'类别':labels,'颜色':colors}
    pal=[int(h[i:i+2],16) for h in colors for i in (0,2,4)]
    assert len(pal)==3*len(labels)
    for name in ['Source','Exchange']:
        path=src/(name+'.npz')
        assert sha(path)==d[name]['缓存摘要']
        with np.load(path)as obj:xyz=obj['xyzuv'];codes=obj['codes']
        shots={}
        for k,c in d['相机'].items():
            for w,h in ([(1920,1080),(2400,1350)]if k in ['A','B','G']else [(1920,1080)]):
                wide=h>1080
                key=k+('Wide' if wide else '')
                face,pane,fp,num=project(xyz,np.asarray(c['world']),codes,w,h,c['focalRatio'],c['near'],c['far'],leaf,bits())
                report=measure(face,pane,fp,wide)
                report['近面裁切交点数']=num
                start=(h-1080)//2
                index=Image.fromarray(face[start:start+1080])
                index.putpalette(pal)
                target=out/(name+'_'+key+'.png')
                index.save(target)
                report['文件摘要']=sha(target)
                shots[key]=report
                print(name,key,[(n,v['可见像素'])for n,v in report['项目'].items()if n in ('树梢','车裙与底板','纸袋','浪沿')],flush=True)
        records[name]=shots
    rec(EV/(tag.lower()+'.json'),records)
if __name__=='__main__':run(*sys.argv[1:])