"""按 UE 厘米坐标写入编辑器导入流。顶点与索引分离，保留源文件的角点属性。"""
from pathlib import Path
import math, json, struct, hashlib
import numpy as np

BASE=Path(__file__).resolve().parents[1]
SRC=BASE/'Input'
KIT=SRC/'Kit'
GEO=SRC/'Geometry'
TEX=SRC/'Textures'
SURVEY=BASE/'Content'/'Survey'
for path in (GEO,TEX,SURVEY):
    path.mkdir(parents=True,exist_ok=True)

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),'utf-8')

def read(path):
    return json.loads(path.read_text('utf-8-sig'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def street(v):
    return [round(100.*float(v[i]),5) for i in (1,0,2)]

def section(p,n,t,uvs,colors):
    stream=np.concatenate((p,n,t,*uvs,colors),axis=1).astype('<f4')
    assert stream.shape[1]==18 and np.isfinite(stream).all()
    return np.ascontiguousarray(stream)

def emit(name,groups,pivot=(0.,0.,0.)):
    # 位置、法线、切线与符号、两组 UV、线性 RGBA。保留原 GLB 绕序，换轴会反转手性。
    folder=SRC/'People' if name.startswith('SK_') else GEO
    folder.mkdir(exist_ok=True)
    path=folder/(name+'.d7m')
    record=dict(mesh=name,parts=[],pivot=list(pivot))
    with path.open('wb') as f:
        f.write(struct.pack('<2I',0x374d3031,len(groups)))
        for label,verts,indices in groups:
            assert label.isascii() and len(label)<64 and len(verts)
            idx=np.asarray(indices,'<u4').reshape(-1,3)
            assert idx.max()<len(verts)
            f.write(struct.pack('<64sII',label.encode(),len(verts),len(idx)))
            f.write(verts.tobytes())
            f.write(idx.tobytes())
            record['parts'].append(dict(slot=label,vertices=len(verts),triangles=len(idx),
                low=verts[:,:3].min(0).tolist(),high=verts[:,:3].max(0).tolist()))
    record['sha256']=sha(path)
    return record

