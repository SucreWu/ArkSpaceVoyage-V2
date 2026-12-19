"""测量右侧平台与车底线的关系。固定 B 和树形，只按第 4 段记录平移列车。"""
from framing import *
from itertools import groupby
def test():
    src=EV/'FrameMesh3'
    d=read(src/'source.json')
    source=src/'Exchange.npz'
    assert sha(PREV)==d['母版'] and sha(source)==d['Exchange']['缓存摘要']
    check=read(EV.parent/'v007/audit.json')
    assert check['摘要']==d['母版']
    wh=read(EV/'framing_check.json')
    assert wh['原始数据']==sha(src/'source.json')
    b=d['相机']['B']
    w,h=1920,1080
    c=np.asarray(b['world'])
    eye=c[:3,3]
    focal=b['focalRatio']*w
    assert np.max(abs(eye-[-9,3,1.62]))<1.e-6
    dims={r[0]:r[5] for r in SURVEY['对象']}
    hood=dims['E_Upper_Hood']
    assert hood[1]==[20,42] and hood[2][1]==13.5
    base=dims['Train_Body.001']
    center=np.mean(base,axis=1)
    center[2]=base[2][0]
    assert np.allclose(center,[56.5,84.,28.32])
    locus=22.
    levels=np.array([0.,.30,.50,.55,.60,.65,.70,.75,.76,.80,.85,.90,1.,1.18,1.7])
    def meet(v,x):
        return eye+(v-eye)*(x-eye[0])/(v[0]-eye[0])
    def ref(p):
        v=meet(p,locus)
        corner=meet(p,hood[0][0])
        return dict(空间点米=list(p),名义边交点=v.tolist(),名义边余米=float(v[2]-hood[2][1]),包盒最西交点=corner.tolist(),包盒最西余米=float(corner[2]-hood[2][1]))
    alpha=BIN/'Textures/T_SC_Leaf_RGBA.png'
    assert d['叶片遮罩']==sha(alpha)
    leaf=np.array(Image.open(alpha).convert('RGBA'))[:,:,3].copy()
    with np.load(source)as obj:
        xyz=obj['xyzuv']
        codes=obj['codes']
    mask=(codes//4>=7)&(codes//4<=9)
    train=xyz[mask].copy()
    assert train[:,:,0].min()>50
    assert np.min(train[:,:,1])>60 and np.max(train[:,:,1])<110
    info=dict(方法='只在 B 固定玩家镜头重投影。沿用回读件第 52 帧的树冠、街景和叶片裁切，只有列车按 v007 实测位移运动。按每个可见车体像素中心反投到 X=22，截取 Y 20–42、Z 从 13.5 起。以连续不透光挡片的高度为唯一变量，未在场景新增挡片或栏杆。',限制='所有跨度均按可见像素数，并非所需的栏杆安全高度。树动、抗锯齿、玻璃反射和人流未加入。此实验只说明连续实物对视线的影响，不能直接推算稀疏栏柱。原始动态母版的射线另列。',来源=sha(source),固定脚底与光心=[[-9,3,0],eye.tolist()],原始台檐包盒=hood,车身中段包盒=base,车底轴=ref(center),车侧下缘=ref(np.array([base[0][0],center[1],28.44])),底板中心下缘=ref(np.array([center[0],center[1],dims['Train_Base.001'][2][0]])),实体挡片候选米=levels.tolist(),逐帧=[],原母版抽查=[dict(帧=r['帧'],车底轴=r['首面']['B']['车底轴'][1][0],侧下缘=r['首面']['B']['车侧下缘'][1][0])for r in check['抽查']])
    shift=train[:,:,1].copy()
    names=['上体','裙板','转向架']
    records=info['逐帧']
    for row in check['逐帧']:
        frame=row['帧']
        dy=row['列车位移米']
        train[:,:,1]=shift+dy
        xyz[mask]=train
        face,_,_,_=project(xyz,c,codes,w,h,b['focalRatio'],b['near'],b['far'],leaf,bits())
        if frame==52:
            reference=EV/'Framing_Check/Exchange_B.png'
            assert sha(reference)==wh['Exchange']['B']['文件摘要']
            assert np.array_equal(np.asarray(Image.open(reference)),face)
        y,x=np.where((face>=7)&(face<=9))
        group=face[y,x]
        v=np.column_stack(((x+.5-w/2)/focal,(h/2-y-.5)/focal,-np.ones(len(y))))@c[:3,:3].T
        assert np.all(v[:,0]>0)
        intersection=eye+v*(locus-eye[0])/v[:,0:1]
        yy=intersection[:,1]
        clearance=intersection[:,2]-hood[2][1]
        band=(hood[1][0]<=yy)&(yy<=hood[1][1])&(clearance>=0)
        entry=dict(帧=frame,车底轴过边Y米=float(meet(center+[0,dy,0],locus)[1]),分类={})
        for i,key in enumerate(names):
            visible=(group==i+7)
            r=np.sort(clearance[band&visible])
            entry['分类'][key]=dict(实际可见=int(visible.sum()),跨平台=int(len(r)),最低余高米=float(r[0]) if len(r)else None,新增遮挡=np.searchsorted(r,levels,side='right').tolist())
        records.append(entry)
        if frame%36==0:print('列车检查到',frame,flush=True)
    assert len(records)==288
    def describe(keys):
        totals=np.array([sum(r['分类'][k]['实际可见'] for k in keys)for r in records],np.int64)
        change=np.array([[r['分类'][k]['新增遮挡']for k in keys]for r in records],np.int64).sum(1)
        first=next(r['帧']for r in records if 20<=r['车底轴过边Y米']<=42)
        out=dict(轴线入段帧=first,实际可见区间=[int(totals.min()),int(totals.max())],实际逐帧合计=int(totals.sum()),精确第52帧=int(totals[51]),挡片实验=[])
        assert np.all(np.diff(change,axis=1)>=0)and np.all(change<=totals[:,None])
        for hei,series in zip(levels,change.T):
            n=int(np.argmax(series))
            out['挡片实验'].append(dict(高度米=float(hei),第52帧损失=int(series[51]),影响帧数=int(np.count_nonzero(series)),单帧最大损失=int(series[n]),最大所在帧=n+1 if series[n]>0 else None,全程损失合计=int(series.sum()),全程损失占比=round(float(series.sum()/totals.sum()),5)))
        return out
    info['车底']=describe(names[1:])
    info['全车']=describe(names)
    info['脚本']=sha(Path(__file__))
    assert info['车底']['精确第52帧']==1455+172
    print('参考轴余高',info['车底轴'],'车底',info['车底']['实际可见区间'])
    print('高度与损失',[(r['高度米'],r['第52帧损失'],r['全程损失占比'])for r in info['车底']['挡片实验']])
    rec(EV/'sill.json',info)
if __name__=='__main__':test()
