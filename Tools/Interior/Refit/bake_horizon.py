"""烘焙 D08 原创海洋行星的云旋、日夜界线和大气薄层。圆盘占一个不透明材质段。"""
from pathlib import Path
import os
import bpy
import numpy as np

folder=Path(os.environ["ARK_REFIT_ART"])/"Unreal"
folder.mkdir(parents=True,exist_ok=True)
size=1024
seed=np.random.default_rng(10830)
field=seed.standard_normal((512,512)).astype(np.float32)


def sat(x):
    return np.clip(x,0,1)


def smooth(a,b,x):
    p=sat((x-a)/(b-a))
    return p*p*(3-2*p)


def mix(a,b,t):
    return a+(b-a)*t[...,None]


def color(n):
    return np.array([(n>>16)&255,(n>>8)&255,n&255],dtype=np.float32)/255


def noise(x,y):
    a=np.floor(x).astype(np.int32)
    b=np.floor(y).astype(np.int32)
    u=smooth(0,1,x-a)
    v=smooth(0,1,y-b)
    def row(j):
        return field[j%512,a%512]*(1-u)+field[j%512,(a+1)%512]*u
    return (row(b)*(1-v)+row(b+1)*v).astype(np.float32)


def bands(a,b,depth=6,fade=.58):
    v=0
    for i in range(depth):
        v+=fade**i*noise(a,b)
        a,b=1.62*a+1.226*b+61,-1.226*a+1.62*b-19
    return v


def vortex(x,y,kx,ky,r,s):
    a=x-kx
    b=y-ky
    roll=s*np.exp(-(a*a+b*b)/(r*r))
    c=np.cos(roll)
    t=np.sin(roll)
    return kx+c*a+t*b,ky-t*a+c*b


def sample(y,x):
    x=((x+.5)/size-.5)*2.198
    y=(.5-(y+.5)/size)*2.198
    r=np.sqrt(x*x+y*y)
    nz=np.sqrt(sat(1-r*r))
    # 斜上方日光，海色在阴面只保留少量蓝色。用球面经纬压缩边缘的云层。
    sun=-.50*x+.793*y+.14*nz
    day=smooth(-.14,1.,sun)
    u=np.arctan2(x,.08+nz)*.74
    v=np.arcsin(np.clip(y,-1.,1.))*.74
    u,v=vortex(u,v,-.23,.56,.25,2.97)
    u,v=vortex(u,v,.45,.53,.24,-2.03)
    u,v=vortex(u,v,.15,.24,.17,-2.37)
    u,v=vortex(u,v,-.14,-.36,.29,3.21)
    a=.7*u+.4*v
    b=v-.25*u
    gust=bands(5*a+23,6*b-17,5)
    pressure=bands(4*a+1,7*b+39,4)
    a+=gust*.031
    b+=pressure*.013
    p=bands(12*a+67,23*b,6,.64)
    q=bands(18*a+41,29*b+6,5,.67)
    front=smooth(-.15,1.60,.63*gust+.39*pressure+.66*p+.26*q)
    ice=smooth(-.12,1.13,.52*q+.35*p+.24*gust-.29)
    haze=smooth(-.8,1.52,noise(u*2+38,v*4.2+40)+.18*q)
    clouds=sat(.72*front+.42*ice)*(.79+.13*sat(q)+.08*sat(p))
    ocean=mix(color(0x0f345f),color(0x1f6988),haze)
    sea=mix(color(0x071128),ocean,day)
    sea=mix(sea,color(0x4085ad),smooth(.54,1,r)*(.16+.39*day))
    bright=mix(color(0x142039),color(0xdce5de),day**1.08)
    sphere=mix(sea,bright,clouds*(.49+.43*day))
    # 薄层散射同时遮蔽纹理接缝。外沿渐消到原星野的底色。
    air=sat(.43+.64*sun)
    aureole=mix(color(0x2c4875),color(0xb4e5f4),air)
    sphere=mix(sphere,mix(color(0x194073),color(0x589ed0),air),smooth(.92,1.01,r)*.79)
    thin=np.exp(-np.maximum(0,r-1)*53.3)
    glow=mix(color(0x060d1f),mix(color(0x174773),color(0x5fb4ee),air),thin)
    sphere=mix(sphere,glow,smooth(.998,1.002,r))
    sphere=mix(sphere,aureole,np.exp(-np.abs(r-1)*139.)*.97)
    return sat(sphere)


rgba=np.ones((size,size,4),dtype=np.float32)
for i in range(0,size,128):
    y,x=np.mgrid[i:i+128,:size].astype(np.float32)
    rgba[i:i+128,:,:3]=sample(y,x)
assert np.isfinite(rgba).all()
img=bpy.data.images.new("D08 深蓝",size,size,alpha=False,float_buffer=False)
img.colorspace_settings.name="Non-Color"
img.pixels.foreach_set(rgba[::-1].ravel())
img.filepath_raw=str(folder/"T_D08Horizon.png")
img.file_format="PNG"
img.save()
print("行星纹理已烘焙",img.filepath_raw)
