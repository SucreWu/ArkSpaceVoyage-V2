"""沿 B、G、D、H 真实折线按距离插补观察姿态。只移动相机，动作锁定共同承重帧。"""
from framing import *
def pose(xyz,yaw,pitch):
    y=radians(yaw);p=radians(pitch)
    mat=np.eye(4)
    mat[:3,0]=[cos(y),-sin(y),0]
    mat[:3,1]=[-sin(y)*sin(p),-cos(y)*sin(p),cos(p)]
    mat[:3,2]=[-sin(y)*cos(p),-cos(y)*cos(p),-sin(p)]
    mat[:3,3]=np.array(xyz)+[0,0,1.62]
    return mat
def route():
    cams={c['id']:c for c in read(BIN/'cameras.json')['views']}
    pts=np.asarray(read(BIN/'walk.json')['routes']['近景复核'],float)
    shots=[]
    dist=0.
    for a,b,i,j,n in [('B','G',0,1,8),('G','D',1,2,16),('D','H',2,4,16)]:
        assert np.allclose(pts[i],cams[a]['foot'])and np.allclose(pts[j],cams[b]['foot'])
        leg=pts[i:j+1]
        runs=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(leg,axis=0),axis=1))]
        for q in range(n+1):
            if q==0 and shots:continue
            t=float(q/n)
            code=a if q==0 else b if q==n else a+b+'%02d'%q
            foot=[float(np.interp(t*runs[-1],runs,leg[:,k]))for k in range(3)]
            def angle(key):return cams[a][key]*(1-t)+cams[b][key]*t
            yaw=angle('yaw');pitch=angle('pitch')
            if code in ['BG04','GD08']:code=code[:2]
            mat=pose(foot,yaw,pitch)
            if code in cams:
                base=np.asarray(cams[code]['matrixWorld'])
                assert np.max(np.abs(mat-base))<1.e-5
                mat=base
            shots.append(dict(id=code,脚底=foot,方位=yaw,俯仰=pitch,沿路米=round(dist+t*runs[-1],4),光心矩阵=mat.tolist(),入表=code in cams))
        dist+=runs[-1]
    return shots
def run():
    folder=EV/'FrameMesh3'
    source=read(folder/'source.json')
    diagnostic=read(EV/'framing_check.json')
    assert diagnostic['原始数据']==sha(folder/'source.json')
    check=source['相机']['G']
    shots=route()
    leaf=np.asarray(Image.open(BIN/'Textures/T_SC_Leaf_RGBA.png').convert('RGBA'))[:,:,3].copy()
    record=dict(帧=52,脚本=sha(Path(__file__)),说明='保留主线折点，按段内水平路程插补原俯仰与方位。B 到 G 分 8 份，G 到 D 分 16 份，D 经街侧折点至 H 分 16 份。定格共同承重，只等间距检查站位，不模拟步行、手势时间或真实转向。新插值位不是玩家固定机位。',口径='1920×1080 像素中心。下表像素次序为纸袋、店员捏口、顾客托底、顾客扶侧。只计算穿过透明层后的最近实体。玻璃前叠以最近透明层计。首组是母版，次组是实际回读重组。',采样=shots)
    for tag in ['Source','Exchange']:
        with np.load(folder/(tag+'.npz'))as data:
            points=data['xyzuv'];codes=data['codes']
        for r in shots:
            mat=np.asarray(r['光心矩阵'])
            a,b,c,n=project(points,mat,codes,1920,1080,check['focalRatio'],check['near'],check['far'],leaf,bits())
            mask=(a>=13)&(a<=16)
            visible=np.bincount(a.ravel(),minlength=27)[13:17].tolist()
            fg=int(np.count_nonzero((b==24)&mask))
            r[tag]=dict(可见像素=visible,前方亭玻璃像素=fg,三只手最少可见像素=min(visible[1:]))
            if r['id']in ['B','G','D','H']:
                expect=diagnostic[tag][r['id']]['可见分类']
                assert visible==[expect.get(labels[k],0)for k in range(13,17)]
            print(tag,r['id'],visible,fg,flush=True)
    record['三手中最小露出面积最多的站位']=max(shots,key=lambda x:x['Exchange']['三只手最少可见像素'])['id']
    record['重组后三手均有像素的站位数']=sum(r['Exchange']['三只手最少可见像素']>0 for r in shots)
    record['重组后玻璃位于手和袋之前的站位数']=sum(r['Exchange']['前方亭玻璃像素']>0 for r in shots)
    rec(EV/'angle.json',record)
if __name__=='__main__':run()