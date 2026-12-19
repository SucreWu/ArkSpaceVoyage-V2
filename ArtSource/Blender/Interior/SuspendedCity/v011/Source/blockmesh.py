"""按 UE 导入的角点格式无损读取网格。长度以厘米为单位。"""
from pathlib import Path
import numpy as np
import struct,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from buffer import GEO,SRC,SURVEY,emit,read,write,sha
def pieces(name):
    path=GEO/(name+'.d7m')
    with path.open('rb') as fp:
        sig,size=struct.unpack('<2I',fp.read(8))
        assert sig==0x374d3031
        for _ in range(size):
            name,n,m=struct.unpack('<64sII',fp.read(72))
            vv=np.frombuffer(fp.read(n*72),'<f4').reshape((-1,18)).copy()
            tri=np.frombuffer(fp.read(m*12),'<u4').reshape((-1,3)).copy()
            yield name.rstrip(b'\0').decode(),vv,tri
        assert not fp.read(1)
def part(name):
    x=list(pieces(name))
    assert len(x)==1
    return x[0]
def compact(data,tri):
    sel,idx=np.unique(tri.flatten(),return_inverse=True)
    return data[sel],idx.reshape(-1,3)
def join(groups):
    v,t,at=[],[],0
    for vv,ii in groups:
        if len(ii)==0:continue
        v.append(vv)
        t.append(ii+at)
        at+=len(vv)
    return np.vstack(v),np.vstack(t)
def table(path=SRC/'baseLayout.json'):
    return {r['id']:r for r in read(path)['actors']}
def segment(name,coord='world'):
    for k,v,t in pieces(name):
        if coord=='world':
            rows=[q for q in table().values() if q['mesh']==name]
            assert len(rows)==1 and not rows[0]['yaw']
            v[:,:3]=(v[:,:3]+rows[0]['pos'])[:,[1,0,2]]*.01
        yield k,v,t
