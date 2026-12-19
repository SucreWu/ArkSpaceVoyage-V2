"""只在 UE 导出流剔除始终背向观察区域的单面构件。母版保留所有原始表面。"""
from itertools import product
from functools import lru_cache
import numpy as np
from blockmesh import SRC,read
@lru_cache(maxsize=1)
def controls():
    # 坐标按 UE 的沿街、横向、竖向排序，单位米。方盒包住 D07Control.cpp 的两个完整自由活动区域。
    points=list(product((.5,36.25),(-32.5,20.5),(1.10,2.1)))
    points+=list(product((.5,10.5),(-33.,-17.),(19.,20.5)))
    ref=read(SRC/'Frozen/Survey/layout.json')
    views=read(SRC/'Frozen/Survey/views.json')['views']+ref['more']+read(SRC/'extra_v012.json')
    points+=[np.array(item['eye'])/100. for item in views]
    # 路线的所有线性插值都在其端点凸包内。
    for layer in ('ground','upper'):
        p=np.array(ref[layer])[:,:3]/100.
        points+=list(product(*zip(p.min(0),p.max(0))))
    return np.unique(np.array(points,dtype='f8'),axis=0)

def retained(v,t):
    p=v[t,:3].astype('f8')*.01
    assert np.min(p[:,:,0])>36.
    n=np.cross(p[:,2]-p[:,0],p[:,1]-p[:,0])
    n/=np.linalg.norm(n,axis=1)[:,None]
    assert ((n*v[t[:,0],3:6]).sum(1)>.99).all()
    # 对每个三角面求摄像区域内可能的最大带符号距离。近共面区域不裁，给光心留出 15 厘米安全余量。
    bound=np.full((len(t),),-np.inf)
    for view in controls():
        np.maximum(bound,np.einsum('ij,j->i',n,view),out=bound)
    delta=bound-(n*p[:,0]).sum(1)
    return delta>=-.15,delta

def optimise(label,name,material,v,t):
    if label!='Dawn03' or material!='M_BL_Finish' or name=='Bend_Interchange_Arcade':
        return t,{}
    keep,signed=retained(v,t)
    evidence=dict(authored=len(t),excluded=int((~keep).sum()),controls=len(controls()))
    if (~keep).any():evidence['worstBehindM']=round(float(-signed[~keep].max()),6)
    return t[keep],evidence
