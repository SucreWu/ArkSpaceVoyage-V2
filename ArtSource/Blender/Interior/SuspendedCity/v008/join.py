"""两片水的侧沿与第 52 帧母面相接。读取 GLB，保持原件，按顶点和面索引交付装配增量。"""
from seam import *
from inventory import fixed
N=102
DIRECTIONS=('Near','Far')
def source_id(side,lod):
    return 'Wave_'+side+'_L'+str(lod)
def tile(side,lod):
    suffix=('_L'+str(lod))if lod else ''
    name='SM_SC_Wave_'+side+suffix+'.glb'
    return next((BIN/'Meshes').rglob(name))
def load_mesh(side,lod):
    f=tile(side,lod)
    m=read(f.with_suffix('.json'))
    assert m['sha256']==sha(f)and m['lod']==lod and m['origin']==[-24.0,80.0,44.4]
    a,ix=read_glb(f)[1][0]
    uv=a['TEXCOORD_1']
    j=np.lexsort((uv[:,0],uv[:,1])).reshape(-1,N)
    ii=j[:-1,:-1].ravel();r=j[:-1,1:].ravel();k=j[1:,1:].ravel();l=j[1:,:-1].ravel()
    assert np.array_equal(ix,np.stack((ii,r,k,ii,k,l),axis=-1).reshape(-1,3))
    assert j.shape==(104//2**lod+1,N)
    return a,ix,j
def build_patch(side,lod,target):
    a,ix,g=load_mesh(side,lod)
    path=tile(side,lod)
    ref,_,mid=target
    acc=[]
    extra=[]
    inactive=[]
    lines=[]
    # 每组只重排左右最外一格。两块之间沿 s=0 的整条共边保留。
    for left in (True,False):
        c=0 if left else N-2
        outer=0 if left else N-1
        if lod==1:
            lines.append(g[:,outer].tolist())
            continue
        if lod==0:
            inactive.extend(g[1::2,outer].tolist())
            lines.append(g[::2,outer].tolist())
            for i in range(0,len(g)-1,2):
                (a0,b0),(a1,b1),(a2,b2)=g[i:i+3,c:c+2]
                if left:acc.extend([(a0,b0,b1),(a0,b1,a2),(a2,b1,b2)])
                else:acc.extend([(a0,b0,a1),(a1,b0,b2),(a1,b2,a2)])
        else:
            line=[int(g[0,outer])]
            for i in range(len(g)-1):
                new=len(a['POSITION'])+len(extra)
                (a0,b0),(a2,b2)=g[i:i+2,c:c+2]
                extra.append(int(mid[2*i+1,outer]))
                line.extend([new,int(g[i+1,outer])])
                if left:acc.extend([(a0,b0,new),(new,b0,b2),(new,b2,a2)])
                else:acc.extend([(a0,b0,new),(a0,new,a2),(a2,new,b2)])
            lines.append(line)
    old=[]
    if lod!=1:old=np.arange(len(ix)).reshape(len(g)-1,N-1,2)[:,[0,-1],:].ravel().tolist()
    fresh={name:values[extra].tolist() for name,values in ref.items()}
    return dict(uri=path.relative_to(BIN).as_posix(),sha256=sha(path),sourceVertices=len(a['POSITION']),sourceTriangles=len(ix),skipTriangles=old,appendTriangles=np.asarray(acc,dtype=int).tolist(),appendVertices=fresh,donorVertexIds=extra,unused=inactive,edges=lines,crest=g[-1 if side=='Near'else 0].tolist(),otherEnd=g[0 if side=='Near'else -1].tolist(),triangles=len(ix)-len(old)+len(acc))
def compile_patch():
    out={}
    for side in DIRECTIONS:
        target=load_mesh(side,1)
        for lod in range(3):out[source_id(side,lod)]=build_patch(side,lod,target)
    return dict(version=SRC.name,units='m',purpose='仅给两块 W2 水片接到本次半米采样的邻面。取自 L1 的边行随表提供，不需要再加载另一套 GLB。原始独立试件不改。',space='原 GLB 顶点、三角形顺序，索引从零开始。补入值为枢轴局部 Blender 坐标，+Z 向上，UV 的 V 向上。解码和复原见 decode.py 与 join.py。',order=['按摘要确认 GLB，先在原始三角形顺序中跳过 skipTriangles。','给原始顶点数组末尾按字段附加 appendVertices，再拼 appendTriangles。','unused 仅为未被使用的原索引。压实顶点后另行映射各索引。','对所有顶点施加同一世界位置的双行波。活动共边与侧线都不能按块单独偏移。'],edges='两侧依次为 u=−33 和 u=25，均从较小 s 排到较大 s。crest 是两片之间的内侧接缝，otherEnd 在 ±26。',tiles=out)
def joined(row,compact=True):
    f=BIN/row['uri']
    assert sha(f)==row['sha256']
    a,ix=read_glb(f)[1][0]
    assert len(a['POSITION'])==row['sourceVertices']and len(ix)==row['sourceTriangles']
    data={k:np.concatenate([v,np.asarray(row['appendVertices'][k],np.float32).reshape(-1,v.shape[1])]) for k,v in a.items()}
    ok=np.ones(len(ix),bool)
    ok[row['skipTriangles']]=False
    idx=np.vstack([ix[ok],np.asarray(row['appendTriangles'],np.int32).reshape(-1,3)])
    assert len(idx)==row['triangles']
    active=np.zeros(len(data['POSITION']),bool)
    active[idx]=True
    assert set(np.flatnonzero(~active))==set(row['unused'])
    u=np.cumsum(active)-1 if compact else np.arange(len(active))
    if compact:data={k:q[active]for k,q in data.items()}
    mapping={name:u[np.array(row[name])]for name in ['edges','crest','otherEnd']}
    return data,u[idx].astype(np.int32),mapping
def positions(a,ix,co):
    p=a['POSITION'][ix].astype(float)+np.array([-24,80,44.4])
    return displacement(p,basis(p,a['COLOR_0'][ix,0]),co)
def mismatch(before,co):
    reports=[]
    for side in DIRECTIONS:
        trace=[]
        for lod in range(3):
            a,ix,g=before[side,lod]
            trace.append(positions(a,g[:,[0,-1]].flatten(),co).reshape(288,-1,2,3))
        for lod in (0,2):
            high,low=(trace[0],trace[1])if lod==0 else (trace[1],trace[2])
            assert np.array_equal(low,high[:,::2])
            actual=high[:,1::2]
            c=low[:,:-1];d=low[:,1:]-c
            offset=actual-c
            ratio=np.clip((offset*d).sum(-1)/(d*d).sum(-1),0,1)
            miss=np.linalg.norm(offset-.5*d,axis=-1)
            dist=np.linalg.norm(offset-ratio[:,:,:,None]*d,axis=-1)
            for j,u in [(0,-33),(1,25)]:
                f,i=map(int,np.unravel_index(miss[:,:,j].argmax(),miss[:,:,j].shape))
                v,k=map(int,np.unravel_index(dist[:,:,j].argmax(),dist[:,:,j].shape))
                reports.append(dict(分块=side,级别=lod,侧线=u,半段偏差峰值米=miss[f,i,j],峰值帧=f+1,细行序号=2*i+1,第52帧半段偏差米=float(miss[51,:,j].max()),点到邻线段最远米=dist[v,k,j],点到邻线段峰值帧=v+1,点到邻线段细行=2*k+1,每帧最大点线距米=dist[:,:,j].max(axis=1).tolist()))
    return reports
def audit(patch):
    co=factors(np.arange(1,289))
    assert np.max(abs(co-np.asarray(read(EV/'seam.json')['插值系数'])))<1.e-6
    before={(s,l):load_mesh(s,l) for s in DIRECTIONS for l in range(3)}
    reports=mismatch(before,co)
    result={}
    for side in DIRECTIONS:
        target,_,ref=before[side,1]
        same=ref[:,[0,-1]].T
        for lod in range(3):
            name=source_id(side,lod)
            row=patch['tiles'][name]
            a,f,ix=joined(row)
            old,_,keys=before[side,lod]
            assert all(np.array_equal(a[k][ix['edges']],target[k][same])for k in a)
            for label in ['crest','otherEnd']:
                assert all(np.array_equal(a[k][ix[label]],old[k][row[label]])for k in a)
            n=errors(a,f)
            assert n['UV退化数']==[0,0]and not n['三角面退化']and not n['几何与法线反向数']
            # 检查仅有预期的四条开边，内部边成对且方向相反。
            all_links=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
            es,c=np.unique(np.sort(all_links,axis=1),axis=0,return_counts=True)
            assert c.max()==2 and np.unique(all_links,axis=0).shape[0]==len(all_links)
            edges={tuple(k)for k in es[c==1]}
            needed={tuple(sorted((x,y)))for ids in [*ix['edges'],ix['crest'],ix['otherEnd']]for x,y in zip(ids,ids[1:])}
            assert edges==needed and len(edges)==306 and len(a['POSITION'])-len(es)+len(f)==1
            gap=np.linalg.norm(positions(a,ix['edges'].ravel(),co)-positions(target,same.ravel(),co),axis=2)
            assert gap.max()==0
            xyz=a['POSITION'].astype(float)+np.array([-24,80,44.4])
            base=basis(xyz,a['COLOR_0'][:,0])
            bounds=envelope(xyz,base)
            # 其余三角面已按同组输入在 seam.py 检验。本处另查新拼三角面是否翻转。
            count=len(row['appendTriangles'])
            if count:
                check=f[-count:]
                ids,slots=np.unique(check,return_inverse=True)
                slots=slots.reshape(-1,3)
                vv=displacement(xyz[ids],base[:,ids],co)
                tri=vv[:,slots]
                cross=np.cross(tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0])
                assert np.min(np.sum(cross*cross[51],axis=-1))>0
            result[name]=dict(原始三角面=len(before[side,lod][1]),装配三角面=len(f),检查=n,开边=len(edges),侧线采样点数=106,对半米采样最大间距米=float(gap.max()),侧边六组属性完全相同=True,动态世界包围米=bounds.tolist(),新增面检查帧数=288 if count else 0)
    return dict(方案摘要=sha(BIN/'join.json'),说明='只检查主浪这两片与半米采样的侧沿。原表中 L0 每 0.25、L1 每 0.5、L2 每 1 米取一行。点到线段按当前行所跨的邻段求最近距离，半段偏差还含沿段向的误差。不是屏幕裂缝宽度。组装后两侧各 53 个顶点与 L1 的六组属性逐项一致。主浪两片之间的 102 点及最外截面均未改动。无整片海边界结论。',初始对应偏差=reports,拼接=result)
if __name__=='__main__':
    data=compile_patch()
    path=BIN/'join.json'
    fixed(path,data)
    q=audit(read(path))
    print('点到对应线段的最大偏差',max(r['点到邻线段最远米']for r in q['初始对应偏差']),'米')
    print('各片三角面',[q['拼接'][k]['装配三角面']for k in q['拼接']])
    fixed(EV/'join.json',q)
