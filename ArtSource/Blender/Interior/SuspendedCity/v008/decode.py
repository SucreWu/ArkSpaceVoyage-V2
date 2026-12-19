"""按二进制 GLB 结构逐一核对附件、索引与实际通道。用于独立于 Blender 导入器的交换检查。"""
from elements import *
def read_glb(path):
    raw=path.read_bytes()
    magic,version,size,hlen,j=struct.unpack_from('<4sIIII',raw)
    assert magic==b'glTF' and version==2 and size==len(raw) and j==0x4e4f534a and hlen%4==0
    doc=json.loads(raw[20:20+hlen])
    l,t=struct.unpack_from('<II',raw,20+hlen)
    assert t==0x004e4942 and hlen+28+l==size
    buffer=memoryview(raw)[28+hlen:]
    def section(i):
        v=doc['bufferViews'][i]
        s=v.get('byteOffset',0)
        e=s+v['byteLength']
        assert s%4==0 and e<=len(buffer)
        return buffer[s:e]
    def access(i):
        a=doc['accessors'][i]
        dt={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]
        v=np.frombuffer(section(a['bufferView']),dtype=dt).reshape(a['count'],-1)
        assert v.shape[1]=={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        if 'min' in a:assert np.allclose(a['min'],v.min(0)) and np.allclose(a['max'],v.max(0))
        return v.copy()
    primitive=[]
    for p in doc['meshes'][0]['primitives']:
        a={k:access(v) for k,v in p['attributes'].items()}
        ix=access(p['indices']).reshape(-1,3)
        assert ix.max()<len(a['POSITION']) and len(ix)>0
        a['POSITION']=local(a['POSITION'])
        a['NORMAL']=local(a['NORMAL'])
        a['TANGENT'][:,:3]=local(a['TANGENT'][:,:3])
        for k in ('TEXCOORD_0','TEXCOORD_1'):a[k][:,1]=1-a[k][:,1]
        primitive.append((a,ix.astype(np.int32)))
    images=[(x['name'],hashlib.sha256(section(x['bufferView'])).hexdigest())for x in doc.get('images',[])]
    return doc,primitive,images
def errors(attr,idx):
    n=attr['NORMAL'];t=attr['TANGENT'];v=attr['POSITION'];color=attr['COLOR_0']
    assert np.isfinite(np.hstack(list(attr.values()))).all()
    assert np.min(color)>=0 and np.max(color)<=1
    assert all(len(a)==len(v) for a in attr.values())
    assert np.all(abs(t[:,3])==1)
    err1=float(max(np.abs(np.linalg.norm(n,axis=1)-1).max(),np.abs(np.linalg.norm(t[:,:3],axis=1)-1).max()))
    err2=float(np.abs(np.sum(n*t[:,:3],axis=1)).max())
    tri=v[idx].astype(np.float64)
    a=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    area=np.linalg.norm(a,axis=1)
    dot=(norm(a)*np.mean(n[idx],axis=1)).sum(axis=1)
    uq=[]
    for layer in ['TEXCOORD_0','TEXCOORD_1']:
        u=attr[layer][idx].astype(np.float64)
        b=u[:,1]-u[:,0];c=u[:,2]-u[:,0]
        uq.append(int(np.count_nonzero(abs(b[:,0]*c[:,1]-b[:,1]*c[:,0])<=1.e-16)))
    return {'三角面':len(idx),'归一误差':err1,'切法正交误差':err2,'UV退化数':uq,'三角面退化':int(np.count_nonzero(area<1.e-11)),'几何与法线反向数':int(np.count_nonzero(dot<=0)),'UV1越界点数':int(np.sum((attr['TEXCOORD_1']<0)|(attr['TEXCOORD_1']>1)))}