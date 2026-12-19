"""交换试件公共格式。所有装配和枢轴坐标使用 Blender 米制，写 GLB 时只换一次轴。"""
from pathlib import Path
from math import sqrt,tau,sin,cos,pi,radians,atan2,hypot
import os,sys,json,hashlib,struct,zlib
from collections import Counter,defaultdict
import numpy as np
SRC=Path(__file__).resolve().parent
ROOT=SRC.parents[4]
PREV=SRC.parent/'v007/SC_Light.blend'
EV=ROOT/'Saved/Cabin/SuspendedCity'/SRC.name
BIN=ROOT/'ArtSource/Derived/Interior/SuspendedCity'/SRC.name
SURVEY=json.loads((EV/'survey.json').read_text('utf8'))
CFG=json.loads((SRC.parent/'v006/input.json').read_text('utf8'))
KIOSK=('Carcass','Door','Piers','Counter','Arms','Canopy','Roof','Shutter','Brew','Display','Service','Parcel')
def rec(path,obj,mode='x'):
    with path.open(mode,encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False)
def read(path):return json.loads(path.read_text('utf8'))
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def norm(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-18)
def gl(x):
    a=x[..., [0,2,1]].copy()
    a[...,2]*=-1
    return a
def local(x):
    a=x[..., [0,2,1]].copy()
    a[...,1]*=-1
    return a
def lin(h):
    v=np.asarray([int(h[i:i+2],16) for i in [0,2,4]])/255
    return np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
def srgb(v):
    v=np.clip(v,0,1)
    return np.floor(np.where(v<=.0031308,12.92*v,1.055*v**(1/2.4)-.055)*255+.5).astype(np.uint8)
MAT={n[3:]:v for n,v in SURVEY['材质'].items()}
for n,h,r,t in [('ruby','F14533',.52,0),('grass','49B05B',.52,0),('indigo','2B6EEF',.52,0),('axis','FFC265',.41,.36),('pearl','DADBC9',.44,.08),('jet','253D43',.41,.15),('paperLight','EDB979',.6,0),('leafCard','71A152',.63,0),('label','E89E56',.4,.17),('test','9D9D9D',.5,0)]:
    MAT[n]=[lin(h).tolist(),r,t]
def limits(pts):return np.min(pts,axis=0).tolist(),np.max(pts,axis=0).tolist()
def item(name,xyz,angle=0,location='街道'):
    return {'id':name,'translation':[float(v) for v in xyz],'angleZ':float(angle),'group':location}
def vertexList(v):return np.asarray(v,dtype=np.float32).reshape(-1,3)
class Bundle:
    def __init__(self,key,group,origin,desc,collision='由独立通行数据承担',path=None,instances=None):
        self.key=key
        self.name='SM_SC_'+key
        self.group=group
        self.origin=np.asarray(origin,dtype=np.float64)
        self.desc=desc
        self.collision=collision
        self.path=path
        self.instances=instances if instances is not None else [item(key,self.origin)]
        self.components=[]
    def add(self,n,v,f,m,shade='flat',**attributes):
        pos=vertexList(np.asarray(v,dtype=np.float64)-self.origin)
        tri=np.asarray(f,dtype=np.int32).reshape(-1,3)
        if not len(tri):raise ValueError(n+' 没有三角面')
        if m.startswith('SC_'):m=m[3:]
        if m not in MAT:raise ValueError('缺少材质 '+m)
        slot='Glass' if m in ['glass','laminate'] else 'Foliage' if m=='leafCard' else 'W2' if m=='Tide' else 'Body'
        self.components.append((dict(name=n,mat=m,slot=slot,shade=shade),dict(v=pos,f=tri,**attributes)))
    def save(self,base,lod):
        root=base/(self.name+'_L'+str(lod))
        out={}
        meta=[]
        for i,(info,a) in enumerate(self.components):
            meta.append({**info,'data':list(a)})
            out.update({str(i)+'_'+k:v for k,v in a.items()})
        if not out:raise ValueError(self.name+' 为空')
        doc=dict(key=self.key,mesh=self.name,group=self.group,description=self.desc,origin=self.origin.tolist(),lod=lod,collision=self.collision,motion=self.path,instances=self.instances,parts=meta)
        out['info']=np.frombuffer(json.dumps(doc,ensure_ascii=False).encode('utf8'),np.uint8)
        with root.with_suffix('.npz').open('xb') as f:np.savez(f,**out)
        return sum(len(a['f']) for _,a in self.components)
def load_bundle(path):
    with np.load(path,allow_pickle=False) as a:
        meta=json.loads(a['info'].tobytes().decode('utf8'))
        chunks=[(c,{k:a[str(i)+'_'+k] for k in c['data']}) for i,c in enumerate(meta.pop('parts'))]
    return meta,chunks
def box(bundle,n,lo,hi,m):
    x,y,z=lo
    a,b,c=hi
    assert x<a and y<b and z<c,(n,lo,hi)
    pts=[(x,y,z),(a,y,z),(a,b,z),(x,b,z),(x,y,c),(a,y,c),(a,b,c),(x,b,c)]
    bundle.add(n,pts,[(0,3,2),(0,2,1),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)],m)
def lathe(bundle,n,ctr,profile,sides,m,ax=2,loop=False):
    pts=[];faces=[]
    for r,h in profile:
        for j in range(sides):
            a=j*tau/sides
            local=[r*cos(a),r*sin(a),h]
            v=[0,0,0]
            for k in range(3):v[(ax+1+k)%3]=local[k]
            pts.append(np.asarray(ctr)+v)
    count=len(profile)
    for i in range(count if loop else count-1):
        for j in range(sides):
            a=i*sides+j;b=i*sides+(j+1)%sides;c=((i+1)%count)*sides+(j+1)%sides;d=((i+1)%count)*sides+j
            faces.extend([(a,b,c),(a,c,d)])
    if not loop:
        t=(count-1)*sides
        for k in range(1,sides-1):faces.extend([(0,k+1,k),(t,t+k,t+k+1)])
    bundle.add(n,pts,faces,m,'soft')
def ring_mesh(bundle,n,curve,width,m,sides):
    pts=[];faces=[]
    up=None
    curve=np.asarray(curve,float)
    for i,p in enumerate(curve):
        direction=norm(curve[min(i+1,len(curve)-1)]-curve[max(i-1,0)])
        if up is None:up=np.eye(3)[np.argmin(abs(direction))]
        up=norm(up-direction*np.dot(up,direction))
        side=np.cross(direction,up)
        for k in range(sides):
            a=k*tau/sides
            pts.append(p+(up*cos(a)+side*sin(a))*width[i])
        if i:
            for k in range(sides):
                a=(i-1)*sides+k;b=(i-1)*sides+(k+1)%sides
                faces+= [(a,b,b+sides),(a,b+sides,a+sides)]
    off=(len(curve)-1)*sides
    for k in range(1,sides-1):faces.extend([(0,k+1,k),(off,off+k,off+k+1)])
    bundle.add(n,pts,faces,m,'soft')
