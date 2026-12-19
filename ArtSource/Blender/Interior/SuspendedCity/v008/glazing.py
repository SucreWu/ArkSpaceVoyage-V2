"""只处理早餐亭陈列柜的三块保护玻璃。按局部折角分组，防止薄端盖把弧面法线拉偏。"""
from decode import *
from exchange import write_glb
def bend(piece):
    p=piece['POSITION'].astype(np.float64)
    uv=piece['TEXCOORD_0'].astype(np.float64)
    before=piece['NORMAL'].astype(np.float64)
    normal=norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    # 在同一三维点以角度加权。相邻光滑面共用方向，垂直封边仍保留硬折线。
    ang=[]
    for j in range(3):
        p1=norm(p[:,(j+1)%3]-p[:,j])
        p2=norm(p[:,(j+2)%3]-p[:,j])
        ang.append(np.arccos(np.clip((p1*p2).sum(axis=1),-1,1)))
    w=np.stack(ang,axis=1)
    by_point=defaultdict(list)
    for i,face in enumerate(p):
        for j,point in enumerate(face):by_point[tuple(point)].append((i,j))
    revised=np.empty_like(before)
    for ids in by_point.values():
        i,j=np.array(ids).T
        q=normal[i]
        ok=(q@q.T)>cos(radians(38))
        revised[i,j]=norm(ok.astype(float)@(q*w[i,j,None]))
    # 在原始 UV0 上重新正交化切向量。手性不变。
    u=uv[:,1]-uv[:,0];v=uv[:,2]-uv[:,0]
    d=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    assert np.all(abs(d)>1.e-14)
    t=((p[:,1]-p[:,0])*v[:,1,None]-(p[:,2]-p[:,0])*u[:,1,None])/d[:,None]
    tangent=norm(t[:,None,:]-revised*(t[:,None,:]*revised).sum(axis=2,keepdims=True))
    assert tangent.shape[0]==len(piece['TANGENT'])
    piece['NORMAL'][:]=revised
    piece['TANGENT'][:,:,:3]=tangent
    def stat(values):
        dot=np.einsum('ijk,ik->ij',values,normal)
        angle=np.degrees(np.arccos(np.clip(dot,-1,1)))
        long=np.ptp(p[:,:,1],axis=1)>1.
        flat=abs(normal[:,1])>.999
        result=dict(法线相对三角面最大角差度=float(angle.max()),超过15度角点数=int((angle>15).sum()),平端面数量=int(flat.sum()))
        if long.any():result['通长面轴向分量峰值']=float(abs(values[long,:,1]).max())
        if flat.any():result['平端面偏角峰值度']=float(angle[flat].max())
        return result
    return dict(三角面=len(p),修正前=stat(before),修正后=stat(revised))
def cabinet(path,meta):
    doc,raw,_=read_glb(path)
    assert len(raw)==2 and doc['materials'][1]['name'].endswith('Glass')
    a,i=raw[1]
    expanded={k:q[i]for k,q in a.items()}
    pos=0
    notes={}
    for name,mat,count in meta['parts']:
        if mat not in ('glass','laminate'):continue
        if name.startswith('Case_Glass_'):
            notes[name]=bend({key:layer[pos:pos+count] for key,layer in expanded.items()})
        pos+=count
    assert len(notes)==3 and pos==len(i)
    values=np.hstack([q.reshape(-1,q.shape[-1])for q in expanded.values()])
    _,at,tri=np.unique(values,return_index=True,return_inverse=True,axis=0)
    attr={k:v.reshape(-1,v.shape[-1])[at]for k,v in expanded.items()}
    tri=tri.reshape(-1,3).astype(np.int32)
    for k in ('POSITION','TEXCOORD_0','TEXCOORD_1','COLOR_0'):
        assert np.array_equal(attr[k][tri],a[k][i])
    assert np.array_equal(attr['TANGENT'][tri,3],a['TANGENT'][i,3])
    stats=errors(attr,tri)
    assert stats['几何与法线反向数']==stats['三角面退化']==0 and stats['切法正交误差']<1.e-5
    meta['vertices']=len(attr['POSITION'])+len(raw[0][0]['POSITION'])
    return {'Body':raw[0],'Glass':(attr,tri)},notes
def compare_corners(raw,new):
    a=read_glb(raw);b=read_glb(new)
    assert a[2]==b[2]and a[0]['materials']==b[0]['materials']
    assert len(a[1])==len(b[1])==2
    changes=[]
    for (old,i),(v,j) in zip(a[1],b[1]):
        result={k:float(np.max(abs(v[k][j]-old[k][i]))) for k in old}
        assert all(result[k]==0 for k in ('POSITION','TEXCOORD_0','TEXCOORD_1','COLOR_0'))
        assert np.array_equal(old['TANGENT'][i,3],v['TANGENT'][j,3])
        if not changes:assert not any(result.values())
        changes.append(result)
    return changes
if __name__=='__main__':
    for p in sorted((BIN/'Meshes').rglob('SM_SC_Kiosk_Frame*.glb')):
        m=read(p.with_suffix('.json'))
        z,r=cabinet(p,m)
        print(p.stem,'顶点',m['vertices'])
        for k,d in r.items():print(k,d['修正前'],d['修正后'])
