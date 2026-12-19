"""生成一列相邻面作侧边验具。边界点来自 v007 原母面，不从交换水块反抄。"""
from join_blend import *
def neighbor(s,original,seg,width):
    inside=set(seg[1:-1,1:-1].ravel())
    first=seg[0,0]
    start=first-width-1
    g=start+np.arange(seg.shape[0]+2)[:,None]*width+np.arange(seg.shape[1]+2)[None,:]
    assert np.array_equal(g[1:-1,1:-1],seg)
    # 只取最外一环的相邻四边形。视为检具，不生成新的海面原型。
    yy,xx=np.indices((g.shape[0]-1,g.shape[1]-1))
    ok=(xx==0)|(yy==0)|(xx==g.shape[1]-2)|(yy==g.shape[0]-2)
    start=g[:-1,:-1][ok]
    ix=np.stack([start,start+1,start+1+width,start+width],axis=1)
    ids,compact=np.unique(ix,return_inverse=True)
    assert not set(ids)&inside
    bind=np.intersect1d(ids,seg.ravel())
    assert len(bind)==410
    origin=np.array([-24.,80.,44.4])
    src=original.data
    base=array(src.shape_keys.key_blocks[0].data,'co',3)
    v=(base[ids].astype(np.float64)-origin).astype(np.float32)
    face=compact.reshape(-1,4)
    m=bpy.data.meshes.new('GaugeRing')
    m.from_pydata(v.tolist(),[],face.tolist())
    m.update()
    idx=array(m.loops,'vertex_index',1,np.int32).ravel()
    for key in ('Drift','Edge','Foam','Preserve'):
        ch=m.attributes.new(key,'FLOAT','CORNER')
        values=array(src.attributes[key].data,'value',1)[ids].ravel()
        ch.data.foreach_set('value',values[idx])
    band=bpy.data.objects.new('GaugeRing',m)
    s.collection.objects.link(band)
    band.location=origin
    move_wave(band,read(EV/'seam.json')['插值系数'])
    note=dict(source=sha(PREV),patch=sha(BIN/'join.json'),spacing=0.5,anchor=origin.tolist(),gridWidth=width,hostVertexIds=bind.tolist(),scope='与两片 W2 同在此母面的 410 个接点。按行内索引递增排列。只在装配时使用，原 v007 没有改动。',coordinates='取原始米制基点双精度减去锚点，再转单精度。相邻点与试件沿用完全相同的锚点、形态键定义、原始 Drift 浮点权重和 24 Hz 相位表。不可直接把局部单精度位移与全局单精度位移混用。',rule='若宿主不能采用公共局部原点，按 hostVertexIds 把装配后接点统一到同一求值结果。检具只复验共原点实现。')
    return band,bind,np.searchsorted(ids,bind),note
