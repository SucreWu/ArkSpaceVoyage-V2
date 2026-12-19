"""按原水面生成局部浪唇、遮光片与鱼影。纹理通道存放周期波斜率、聚光强度和波高。"""
from buffer import *
from PIL import Image
import random
from math import sin,cos,tau
rng=random.Random(17)
data={}
def simple(name,slot,points,uv,faces,colors):
    a=np.asarray(points,float)
    norm=np.zeros_like(a)
    norm[:,2]=1.
    tangent=np.tile([1.,0.,0.,1.],(len(a),1))
    v=section(a*100.,norm,tangent,[np.array(uv),np.zeros((len(a),2))],np.array(colors))
    data[name]=emit('SM_FX_'+name,[(slot,v,faces)])

def shafts():
    pts=[];uv=[];faces=[];colors=[]
    # 方向与主光一致。每束独立终止于接收面上方，斜视时仍有层次。
    for x,y,z,width,end,energy in [(77,-25,37.,5.4,3.,.68),(80,-21,38.,1.3,9.,.72),(84,-27.,39.,2.6,5.,.6),
        (65,-22,40.,8.5,2.,.44),(71,-28,40.,2.8,5.,.43),(33,-19,42.,5.,1.,.5),(28,-22,41.,2.,1.,.52),
        (23,-26,40.,3.3,1.,.42),(51,-24.,41.,5.,4.,.38)]:
        i=len(pts)
        for k in range(2):
            dz=(z-end)*k
            for sign in [-1,1]:
                w=width*sign*(1.+k*.66)
                pts.append([x-dz*.28+.23*w,y+dz*.91+w,z-dz])
                uv.append([(sign+1)/2,k])
                colors.append([energy,(x%7)/7.,.0,energy])
        faces.extend([(i,i+1,i+2),(i+1,i+3,i+2)])
    simple('Shafts','M_FX_Shafts',pts,uv,faces,colors)

def fish():
    points=[];uv=[];faces=[];colors=[]
    for i in range(38):
        x=70.+rng.uniform(-4.,8.)
        y=-4.+(x-73.)*.74+rng.uniform(-7.,6.)
        z=41.85-rng.uniform(.2,2.7)+.08*(x-73.)
        scale=rng.uniform(.49,1.1)
        speed=rng.random()
        theta=rng.uniform(-.55,.1)
        def vertex(u,v,w):
            points.append([x+scale*(v*cos(theta)-u*sin(theta)),y+scale*(u*cos(theta)+v*sin(theta)),z+scale*w])
            uv.append([u,speed])
            colors.append([.05,.18,.22,speed])
        first=len(points)
        for u,r in [(-.81,.025),(-.45,.136),(.0,.209),(.38,.168),(.59,.04)]:
            for k in range(6):
                angle=k*tau/6.
                vertex(u,sin(angle)*r,cos(angle)*r)
        for j in range(4):
            for k in range(6):
                a=first+6*j+k;b=first+6*j+(k+1)%6
                faces.extend([(a,b,b+6),(a,b+6,a+6)])
        for s in (-1,1):
            a=len(points)
            vertex(-.66,0.,.015);vertex(-1.05,s*.252,s*.195);vertex(-.91,0.,.0)
            vertex(-.2,s*.08,0.);vertex(.25,s*.118,0.);vertex(-.17,s*.375,-.09)
            faces.extend([(a,a+1,a+2),(a+3,a+4,a+5)])
    simple('Shoal','M_FX_Shoal',points,uv,faces,colors)

def lip():
    # 内外两个浪片不复制整个海面，只提取向下卷的高权重薄边。
    buf=[];idx=[];start=0
    for tile in ('Near','Far'):
        raw=(GEO/('SM_SC_Wave_'+tile+'.d7m')).read_bytes()
        vs,ts=struct.unpack_from('<II',raw,72)
        a=np.frombuffer(raw,'<f4',vs*18,80).reshape(-1,18)
        t=np.frombuffer(raw,'<u4',ts*3,80+72*vs).reshape(-1,3)
        use=t[a[t,15].max(axis=1)>.27]
        picks,ix=np.unique(use.ravel(),return_inverse=True)
        b=a[picks].copy()
        b[:,:3]+=b[:,3:6]*5.5
        buf.append(b);idx.append(ix.reshape(-1,3)+start);start+=len(b)
    data['Lip']=emit('SM_FX_Lip',[('M_FX_Lip',np.concatenate(buf),np.concatenate(idx))],[8000.,-2400.,4440.])

def field():
    # 计算平滑的周期波高场与折射后的面积压缩。卷积以环绕边界采样。
    N=768
    rng=np.random.default_rng(8807)
    from scipy.ndimage import gaussian_filter, map_coordinates
    z=np.zeros((N,N))
    for period,amp in [(78,1.),(39,.72),(17,.34),(8,.175),(4,.098),(2,.044),(1,.017)]:
        a=gaussian_filter(rng.standard_normal(z.shape),[period*.7,period*1.38],mode='wrap')
        z+=amp*a/a.std()
    y,x=np.mgrid[0:N,0:N]
    z=map_coordinates(z,[y+21.*np.sin(tau*x/N*3.)+5.*np.cos(tau*y/N*7.),x+12*np.sin(tau*y/N*2.)],order=1,mode='grid-wrap')
    z=z/z.std()
    def gradient(arr,k):return (np.roll(arr,-1,k)-np.roll(arr,1,k))*.5
    sx,sy=gradient(z,1),gradient(z,0)
    caustic=np.zeros_like(z)
    for blur,scale in [(13.,3500.),(6.,1400.),(3.,380.)]:
        w=gaussian_filter(z,blur,mode='wrap')
        xx=(x+scale*gradient(w,1))%N
        yy=(y+scale*gradient(w,0))%N
        index=yy.astype(int)*N+xx.astype(int)
        rays=np.bincount(index.ravel(),minlength=N*N).reshape(N,N)
        caustic+=gaussian_filter(rays,1.65,mode='wrap')
    tex=np.stack([.5+.18*sx/sx.std(),.5+.18*sy/sy.std(),np.maximum(0.,caustic*.35-.65)**1.25*.66,.5+z*.18],axis=2)
    Image.fromarray(np.rint(np.clip(tex,0,1)*255).astype('uint8')).resize((1024,1024),Image.Resampling.BICUBIC).save(TEX/'T_Swell.png')
    print('水体场四通道均值',tex.mean((0,1)))
shafts();fish();lip()
write(SRC/'effects.json',data)
field()
