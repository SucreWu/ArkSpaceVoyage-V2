"""高台双画幅只改变纵向范围。对实走母版各帧做近裁切、遮挡和透明隔板检查。"""
from framing import *
from itertools import groupby
from collections import Counter
def spans(frames):
    groups=[]
    for _,group in groupby(enumerate(frames),lambda pair:pair[1]-pair[0]):
        ids=[v for _,v in group]
        groups.append([ids[0],ids[-1]])
    return groups
land={'交接台面':(20,),'主树叶片':(4,21),'第二节窗带':(22,),'纸袋':(13,),'列车全体':(7,8,9,22)}
def flags():
    f=np.zeros(27,np.uint16)
    for j,codes in enumerate(land.values()):
        for label in codes:f[label]|=1<<j
    return f
def stats(face,pane,before):
    facts={}
    area=np.bincount(face.ravel(),minlength=27)
    for j,(label,ids)in enumerate(land.items()):
        included=(before&(1<<j))!=0
        cut=int(included.sum())
        placed=sum(int(area[i])for i in ids)
        source=face[included]
        assert sum(int((source==i).sum())for i in ids)==placed
        materials=np.bincount(source,minlength=27)
        mask=np.zeros(27,bool)
        mask[list(ids)]=True
        glass=int((pane[included][mask[source]]==23).sum())
        other=sorted([(int(k),int(count))for k,count in enumerate(materials)if count and k not in ids],key=lambda p:-p[1])
        assert sum(n for k,n in other)+placed==cut
        facts[label]=dict(可见=placed,单独入画=cut,隔栏板玻璃=glass,前方类别=other)
    return facts
def one(row,geo,idx,dst,orig,r,points):
    assert row['帧']==r['帧']==points['帧']
    k=row['帧']
    cam=np.array(r['世界矩阵'])
    c=row['焦面比']
    alpha=np.zeros((1,1),np.uint8)
    assert not np.any(idx%4==1)
    def evaluate(w,h,flags0):
        return project(geo,cam,idx,w,h,c,row['近面'],row['远面'],alpha,flags0)[:3]
    default=evaluate(1600,900,flags())
    full,pane,fp=default
    broad=evaluate(1600,720,flags())
    delta=[int(np.sum(a[90:810]!=b))for a,b in zip(default,broad)]
    row.update(标准=stats(*default),宽屏=stats(*broad),裁切与独立宽屏差=delta)
    if k==52:
        # 不使用补看点代替实走矩阵。用同一个矩阵重新投影第 52 帧的独立精模输入。
        static=EV/'FrameMesh3/Source.npz'
        assert orig['Source']['缓存摘要']==sha(static)
        with np.load(static)as cache:
            a=cache['xyzuv'];b=cache['codes']
        v=project(a,cam,b,1600,900,c,row['近面'],row['远面'],alpha,bits())[0]
        plain=full.copy()
        plain[plain==20]=2
        plain[plain==22]=7
        row['同源复查']=dict(复查帧=52,几何直接对照=sha(static),折回类别差=int(np.sum(plain!=v)),像素数=int(plain.size))
    def pack(frame,tail):
        p=dst/(str(k).zfill(4)+tail+'.png')
        im=Image.fromarray(frame)
        pal=colors[:]
        pal[20]='ff9f57'
        pal[22]='82e5ff'
        pal[21]=pal[4]='84d16b'
        pal[13]='ffe969'
        pal[7]=pal[8]=pal[9]='387897'
        pal[2]='815235'
        pal[1]='22383e'
        im.putpalette([int(h[i:i+2],16)for h in pal for i in (0,2,4)])
        im.save(p,compress_level=3)
        return sha(p)
    row['画面摘要']=pack(full,'')
    if any(delta):row['宽屏独立摘要']=pack(broad,'w')
    return row
def receive(pipe):
    length=pipe.read(4)
    if len(length)!=4:raise ValueError('未收到完整帧头')
    n=struct.unpack('<I',length)[0]
    if n==0:return
    assert n<65536
    block=json.loads(pipe.read(n))
    m=block['同帧三角面']
    assert 10000<m<8000000
    geom=np.frombuffer(pipe.read(m*60),dtype=np.float32).reshape(m,3,5)
    idx=np.frombuffer(pipe.read(m),dtype=np.uint8)
    digest=hashlib.sha256(memoryview(geom))
    digest.update(memoryview(idx))
    assert digest.hexdigest()==block['求值摘要']
    return block,geom,idx
def summary(samples):
    report={}
    for key in ('标准','宽屏'):
        def measure(terms):
            rows=[r['帧']for r in samples if all(r[key][i]['可见']for i in terms)]
            return dict(帧数=len(rows),帧段=spans(rows))
        entries={label:measure([label])for label in land}
        entries['三处可见']=measure(['交接台面','主树叶片','第二节窗带'])
        entries['纸袋叶窗']=measure(['纸袋','主树叶片','第二节窗带'])
        entries['台面叶车']=measure(['交接台面','主树叶片','列车全体'])
        central=[r['帧']for r in samples if all(loc is not None for loc in r['画幅投影'][key].values())]
        entries['三点入画']=dict(帧数=len(central),帧段=spans(central))
        report[key]=entries
        print(key,{k:entries[k]for k in ('三点入画','三处可见','纸袋叶窗','台面叶车')},flush=True)
    return report
def run(tag,plan):
    path=EV/tag
    path.mkdir(exist_ok=False)
    prev=EV.parent/'v007'
    real=read(prev/'recall.json')
    guide=read(prev/'pitch.json')
    orig=read(EV/'FrameMesh3/source.json')
    stamps={p.name:sha(p)for p in [prev/'recall.json',prev/'pitch.json',prev/'audit.json',SRC/'deck_source.py',SRC/'deck_project.py',SRC/'framing.py',SRC/'mask_source.py']}
    rows=[]
    while True:
        frame=receive(sys.stdin.buffer)
        if frame is None:break
        row,geo,idx=frame
        f=row['帧']
        result=one(row,geo,idx,path,orig,real['实测'][f-1],guide['逐帧'][f-1])
        rows.append(result)
        if f in (1,35,36,52,75,76,166,225)or f%48==0:
            print('几何投影',f,[list(a['可见']for a in result[key].values())for key in ('标准','宽屏')],result['裁切与独立宽屏差'],result.get('同源复查',{}),flush=True)
        del geo,idx,frame
    assert [r['帧']for r in rows]==[int(v)for v in plan.split(',')]
    names=labels[:]
    names[20]='交接台面'
    names[22]='第二节窗带'
    report=dict(来源=real['摘要'],核对=stamps,类别=names,判读分组=land,标准画面=[1600,900],宽屏画面=[1600,720],逐帧=rows,最大画内坐标差=max(r['画内坐标最大差']for r in rows),裁切差合计=np.sum([r['裁切与独立宽屏差']for r in rows],axis=0).tolist(),汇总=summary(rows),口径='沿 v007 实走相机用实际求值三角形。交接台面取 Counter_Top 的 Y 15.50 至 16.95 米、Z 不低于 0.9999 米部分。树冠统计真实叶面，不含树枝和树池。窗带只取第二节 Train_Glow.001。另列整车和移动纸袋。玻璃单列。每像素中心一次，无遮挡的投影与被挡后的可见量分开统计。三处可见的定义是三类各有至少一个可见像素，不能作为辨识阈值。',范围='标准与宽屏在两个独立画布栅格化，同时计算等横向视场的中间裁切差。色块只复盘几何遮挡，不计折射、亮度、材质、景深和抗锯齿。画面以实际 Cycles 原帧为准。单帧分类只与 v007 对应。')
    rec(EV/(tag+'.json'),report)
if __name__=='__main__':run(*sys.argv[1:])
