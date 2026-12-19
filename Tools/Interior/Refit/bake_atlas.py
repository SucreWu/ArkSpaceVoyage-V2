"""按模型的 UV 分区创建原始表面材质，纹理均由叶脉、截面与工艺参数求值。"""
from pathlib import Path
import os
import json
import math
import bpy
import numpy as np

root=Path(os.environ["ARK_REFIT_ART"])
fields=json.loads((root/"单格.json").read_text("utf-8"))["图集"]
bake=root/"Bake"
rng=np.random.default_rng(5142)
size=1024
pbr=np.zeros((size,size,7),np.float32)
pbr[:,:,3]=.64
pbr[:,:,4]=0
pbr[:,:,5]=1
pbr[:,:,6]=0
sat=lambda x:np.clip(x,0,1)
bell=lambda x:np.exp(-x*x)
mix=lambda a,b,t:a+(b-a)*t
rgb=lambda x:np.array([(x>>16)&255,(x>>8)&255,x&255])/255
def smooth(x):
    x=sat(x)
    return x*x*(3-2*x)


def field_noise(h,w,p):
    # 仅生成平稳的低频扰动，用于主脉叶肉、矿物颗粒和薄陶瓷的釉下变化。
    n=rng.normal(size=(h//p+3,w//p+3))
    y,x=np.mgrid[:h,:w]/p
    i,j=y.astype(int),x.astype(int)
    v,u=smooth(y-i),smooth(x-j)
    return mix(mix(n[i,j],n[i,j+1],u),mix(n[i+1,j],n[i+1,j+1],u),v)


def foliage(idx,u,v,n1,n2,n3,n4):
    # 宽头外叶、展叶和偏亮的内心由同一叶序连续变化。主脉从下至上变细，侧脉略微错生。
    a=(u-.5)*2+.028*np.sin(7*v)*np.sin(math.pi*v)
    x=np.abs(a)
    axis=sat(v)
    wave=v-.181*x**1.46-.025*x+.012*n2+.037*(a>0)
    branch=wave*8.7+.18*np.sin(wave*10.4)
    len_vein=smooth((1-x)*2.6)*smooth(1.1-axis)
    secondary=bell(np.sin(math.pi*branch)/(.119+.066*(1-axis)))*len_vein
    fine=bell(np.sin(math.pi*(branch*3.1+.9*x+.07*n2))/.24)*len_vein
    midrib=bell((a/(.065-.048*axis)))
    channel=bell((x-.064+.02*axis)/.034)
    freckles=bell((n1-1.85)/.46)*bell((n2+1.1)/.44)
    face=rgb([0x286749,0x448959,0x8ab351][idx])
    edge=rgb([0x59a574,0x89bd68,0xd4df86][idx])
    foot=rgb([0x8bb46e,0xa3cd80,0xd5e095][idx])
    base=mix(face,edge,sat(.16+.22*axis+.58*x**3+.09*n1+.04*n2)[...,None])
    base=mix(base,foot,(.74*smooth((.31-axis)*4))[...,None])
    base=mix(base,rgb(0xd4e89f),sat(.62*midrib+.33*secondary+.073*fine)[...,None])
    base*= (1+.036*n1+.029*n2+.018*n3+.012*n4-.08*channel-.069*freckles)[...,None]
    rough=sat(.476+.035*n1+.042*n2+.021*n3+.01*n4-.073*midrib-.042*secondary+.03*channel)
    ao=.86+.13*axis-.114*smooth((.24-axis)*5)-.038*channel
    height=.66*midrib+.126*secondary+.025*fine+.102*n1+.072*n2+.026*n3+.004*n4-.038*channel
    return base,rough,0,ao,height


palette={
    "stem":(0xabcb77,.49,0),       "ceramic":(0xcdd4cf,.43,.015),
    "steel":(0x97aeba,.361,.71),   "enamel":(0x456777,.423,.04),
    "rubber":(0x1d3239,.798,.0),  "brass":(0xd49e5c,.338,.70),
    "clay":(0x6b4937,.89,.0),    "supply":(0x32858b,.36,.13),
    "return":(0x476171,.47,.46), "panel":(0xc4d1d0,.42,.05),
    "wet":(0x275151,.381,.10),    "rail":(0x3a6673,.37,.25),
    "porcelain":(0xe2e0cc,.307,.02), "milk":(0xfff7e7,.52,0),
    "mint":(0x8dffe1,.5,0),      "gold":(0xffbf5a,.5,0)
}
def hardware(key,u,v,n1,n2,n3,n4):
    color,rough,metal=palette[key]
    rgb0=rgb(color)
    mottled=.023*n1+.014*n2+.010*n3+.006*n4
    height=n2*.015+n3*.006+n4*.001
    ao=1-.04*bell((v-.1)/.05)
    stain=bell((n2-1.5)/.43)*bell((n1+.5)/.75)
    if key=="wet":
        # 只在接头带和水位处保留水珠高光，无透明叠层。
        waterline=bell((v-.76-.011*n1)/.023)
        contour=bell((n2-1.32)/.27)*smooth((n3-.3)*1.1)
        bead=bell((n2-1.8)/.59)*smooth((n3-.2)*2)*sat((u-.58)*4)
        mottled+=waterline*.23+bead*.18+.04*contour
        rough=sat(.52-.24*waterline-.31*bead-.11*contour)
        height+=bead*.28+.038*waterline
    if key=="steel" or key=="brass":
        grain=np.sin(v*217+n2*.8)*np.sin(v*69+n1*.6)
        rough+=.06*grain+.03*n1
        mottled+=.027*grain
    if key=="clay":
        mottled+=n2*.09+n3*.09-.11*stain
        height+=n2*.3+n3*.1
    if key=="stem":
        mottled+=np.sin(35*u)*.038+.12*(1-v)
    if key in ("porcelain","panel","rail"):
        seam=bell((v-.17)/.025)
        edge=bell((v-.91)/.034)
        wear=stain*edge
        mottled+=.048*edge-.115*seam-.056*wear
        rough+=.08*edge-.034*wear
        height+=.055*edge-.091*seam
    base=rgb0*(1+mottled[...,None])
    if key=="porcelain":
        # 导流标识和快拆区，使用方向和三道短刻度，不生成虚构文字。
        inset=smooth((.064-np.abs(u-.5))*500)*smooth((.24-np.abs(v-.59))*68)
        base=mix(base,rgb(0x274b55),inset[...,None])
        arrows=np.maximum.reduce([bell((u-c+.011*np.abs(2*v-1.18))/.0022) for c in (.481,.507,.533)])
        marks=smooth((.17-np.abs(v-.59))*44)*arrows
        base=mix(base,rgb(0x9fecd3),marks[...,None])
        notch=bell((np.abs(u-.5)-.287)/.00135)
        base*=1-.35*notch[...,None]
        height+=.032*marks-.083*notch
    if key=="rail":
        tick=bell((np.sin(math.pi*u*114))/.40)*smooth((v-.47)*37)*smooth((.81-v)*38)*smooth((u-.275)*240)*smooth((.409-u)*240)
        base=mix(base,rgb(0xa3bab3),tick[...,None])
    return base,rough+.017*n2,metal,ao,height


for key,(left,top,right,bottom) in fields.items():
    h,w=bottom-top,right-left
    pad=9 if key.startswith("leaf") else 10
    yp,xp=np.mgrid[:h,:w]
    u=sat((xp+.5-pad)/(w-2*pad))
    v=1-sat((yp+.5-pad)/(h-2*pad))
    noises=[field_noise(h,w,p) for p in (26,9,3,1)]
    vals=(foliage(int(key[-1]),u,v,*noises) if key.startswith("leaf") else hardware(key,u,v,*noises))
    tile=pbr[top:bottom,left:right]
    tile[:,:,:3]=vals[0]
    for col,value in enumerate(vals[1:],3):
        tile[:,:,col]=value
    # 从模型表面采集的 AO 对同一材质多次使用的区域求加权平均，局部光照细节仍由第二 UV 存储。
    hits=np.load(bake/"遮蔽射线.npy")
    hits[:,:2]*=1024
    sel=hits[(hits[:,0]>=left)&(hits[:,0]<right)&(hits[:,1]>=top)&(hits[:,1]<bottom)]
    if len(sel):
        amount=0
        weight=0
        bins=10 if key.startswith("leaf") else 3
        for t in range(bins):
            loc=(t+.5)/bins
            pos=1-(sel[:,1]-top)/h
            pool=np.exp(-((pos-loc)*bins*.69)**2)
            avg=float(np.average(.79*sel[:,2]+.21*sel[:,3],weights=pool))
            kernel=bell((v-loc)*bins*.81)
            amount+=avg*kernel
            weight+=kernel
        tile[:,:,5]*=np.clip(.61+.39*amount/weight,.66,1)
    tile[:pad]=tile[pad]
    tile[-pad:]=tile[-pad-1]
    tile[:,:pad]=tile[:,pad:pad+1]
    tile[:,-pad:]=tile[:,-pad-1:-pad]


def output(filename,data):
    img=bpy.data.images.new(filename,size,size,alpha=False,float_buffer=True)
    img.colorspace_settings.name="Non-Color"
    px=np.ones((size,size,4),dtype=np.float32)
    px[:,:,:3]=sat(data[::-1])
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw=str(bake/(filename+".png"))
    img.file_format="PNG"
    img.save()


height=pbr[:,:,6]
dy,dx=np.gradient(height)
norm=np.stack([-1.25*dx,1.25*dy,np.ones_like(height)],axis=2)
for left,top,right,bottom in fields.values():
    norm[top:top+2,left:right]=norm[bottom-2:bottom,left:right]=(0,0,1)
    norm[top:bottom,left:left+2]=norm[top:bottom,right-2:right]=(0,0,1)
norm/=np.linalg.norm(norm,axis=2,keepdims=True)
output("base",pbr[:,:,:3])
output("normal",norm*.5+.5)
output("roughness",pbr[:,:,3:4])
output("metallic",pbr[:,:,4:5])
output("occlusion",pbr[:,:,5:6])
(root/"HydroPlate.obj").write_text("o Hydro\nv -1 0 -1\nv 1 0 -1\nv 1 0 1\nv -1 0 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 -1 0\nf 1/1/1 2/2/1 3/3/1 4/4/1\n",encoding="utf-8")
print("叶脉及釉面生成完毕，遮蔽样本合计",len(hits),"图集",size)
