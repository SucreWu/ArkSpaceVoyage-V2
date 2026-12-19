"""从落盘 GLB 独立检查角点，跨材质槽以二维分离轴法检查烘焙 UV。"""
from decode import *
from PIL import Image
def overlap(uv):
    # 沿投影轴扫过包围盒。仅共边的三角形不算重叠，投影容差 1e-10。
    eps=1.e-10
    lo=uv.min(1);hi=uv.max(1)
    order=np.argsort(lo[:,0])
    end=np.searchsorted(lo[order,0],hi[order,0]-eps)
    u=lo[order];v=hi[order]
    left=[];right=[]
    for i,j in enumerate(end):
        if j<=i+1:continue
        sel=np.flatnonzero((v[i+1:j,1]>u[i,1]+eps)&(u[i+1:j,1]<v[i,1]-eps))
        if len(sel):
            left.extend([order[i]]*len(sel));right.extend(order[sel+i+1])
    result=[]
    for begin in range(0,len(left),4000):
        i=np.array(left[begin:begin+4000]);j=np.array(right[begin:begin+4000])
        p=uv[i];q=uv[j]
        e=np.concatenate([np.roll(p,-1,1)-p,np.roll(q,-1,1)-q],axis=1)
        axes=norm(e[:,:,::-1]*[1,-1])
        a=p@axes.swapaxes(1,2);b=q@axes.swapaxes(1,2)
        depth=np.minimum(a.max(1),b.max(1))-np.maximum(a.min(1),b.min(1))
        hits=np.flatnonzero((depth>eps).all(1))
        result.extend([[int(i[k]),int(j[k])] for k in hits])
    return len(left),result
def inspect_file(path,base):
    meta=read(path.with_suffix('.json'))
    doc,prim,imgs=read_glb(path)
    assert meta['sha256']==sha(path) and [x[1] for x in imgs]==[sha(base/'Textures'/t['file']) for t in meta['textures']]
    assert len(prim)==len(doc['materials'])==len(meta['materials'])
    tri=[]
    key=meta['key']
    pos=[];tex=[]
    for a,ix in prim:
        # 以物理空间的角点存储，独立验证拓扑与 UV 退化。
        tri.append(errors(a,ix))
        pos.append(a['POSITION'][ix])
        tex.append(a['TEXCOORD_1'][ix])
    pts=np.concatenate(pos)
    uv=np.concatenate(tex).astype(np.float64)
    assert len(pts)==meta['triangles']
    _,idx=np.unique(pts.reshape(-1,3),axis=0,return_inverse=True)
    keys=np.sort(idx.reshape(-1,3),axis=1)
    _,rev,cnt=np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    dup=np.flatnonzero(cnt[rev.reshape(-1)]>1)
    n,hits=overlap(uv)
    r={'文件':meta['uri'],'摘要':meta['sha256'],'三角面':len(pts),'槽数':len(prim),'直接检查':tri,'共位重复面数':len(dup),'重复示例':dup[:20].tolist(),'包围盒候选':n,'UV1内部相交对数':len(hits),'内部相交示例':hits[:12],'边界说明':meta['defects']}
    for name,border,bad,rev in meta['defects']:
        assert name in ['LeafFans','Fronds','Tide_Near','Tide_Far']and border>0 and bad==0 and rev==0
    if len(hits)or len(dup):print('请复查',path.name,len(hits),'对烘焙面相交',len(dup),'个三角面完全重合',flush=True)
    return r
def run(base,label):
    items=[inspect_file(p,base) for p in sorted((base/'Meshes').rglob('*.glb'))]
    # 排除同格边界，检查 1−V 及绿通道约定。
    mat=np.asarray(Image.open(base/'Textures'/'T_SC_Dome_N.png'))
    assert mat[160,256,1]>128 and mat[350,256,1]<127
    agg={k:sum(r[k] for r in items)for k in ['三角面','共位重复面数','包围盒候选','UV1内部相交对数']}
    print('共检查',len(items),'份，统计',agg,flush=True)
    rec(EV/(label+'.json'),{'逐件':items,'口径':'独立解析 GLB 顶点，逐件跨全部材质槽。只在烘焙坐标内部投影交叠才报错。共位重复只计顶点集相同的完整三角形，不替代装配干涉检查。非流形按拆 UV 之前的原始组件计，叶片和水面单独登记开放边。','法线片绿色上下':[int(mat[160,256,1]),int(mat[350,256,1])],'合计':agg})
if __name__=='__main__':
    name,label=sys.argv[1:]
    run(BIN if name=='Final' else EV/name,label)
