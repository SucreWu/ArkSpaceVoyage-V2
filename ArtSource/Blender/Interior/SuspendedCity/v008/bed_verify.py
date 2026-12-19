"""独立复查边界像素。用双精度世界空间射线取实交点，再验证三档地板与口沿完全共边。"""
from bed import *
from PIL import Image
def hits(ray,eye,v):
    a=v[:,1]-v[:,0]
    b=v[:,2]-v[:,0]
    start=eye-v[:,0]
    p=np.cross(ray,b)
    q=np.cross(start,a)
    def mul(i,j):return np.sum(i*j,axis=1)
    det=mul(a,p)
    div=np.divide(1.,det,out=np.zeros_like(det),where=det!=0)
    u=mul(start,p)*div
    w=(q@ray)*div
    dist=mul(b,q)*div
    ok=(u>=0)&(w>=0)&(u+w<=1)&(dist>0)
    return sorted(dist[ok].tolist())
def verify():
    d=read(EV/'FrameMesh3/source.json')
    record=read(EV/'depth_order.json')
    pts,faces,data=make()
    assert data==read(BIN/'mount.json')
    store=read(BIN/'instances.json')
    i=next(k for k in store['instances']if k['model']=='Kiosk_Frame')
    m=next(k for k in store['models']if k['id']=='Kiosk_Frame')
    top=deck(m,i).astype(float)
    ring=pts[8:12].astype(float)
    start=EV/'FrameMesh3/Exchange.npz'
    with np.load(start)as src:xyz=src['xyzuv']
    mask=np.ones(len(xyz),bool)
    for j in range(3):mask&=np.isin(xyz[:,:,j],pts[:8,j]).all(axis=1)
    assert mask.sum()==12
    before=xyz[mask,:,:3].astype(float)
    pocket=pts[faces].astype(float)
    rows=[]
    changes=[]
    for name in ('H','D','G','B','BWide','GWide'):
        x=record['对照'][name+'_0']
        cam=d['相机'][name[0]]
        width=2400 if 'Wide'in name else 1920
        focal=width*cam['focalRatio']
        matrix=np.asarray(cam['world'],float)
        eye=matrix[:3,3]
        path=EV/x['嵌平']['诊断图']
        assert sha(path)==x['嵌平']['图像摘要']
        ys,xs=np.where(np.asarray(Image.open(path))==2)
        assert len(xs)==x['嵌平']['变化像素']
        b=x['嵌平']['范围']
        if len(xs)>0:assert len(xs)<=2 and b==[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]
        for level in (0,1,2):
            r=record['对照'][name+'_'+str(level)]
            assert len(xs)==r['嵌平']['变化像素'] and b==r['嵌平']['范围']
        changes.append(dict(镜头=name,初始=x['起初']['变化像素'],修正=x['嵌平']['变化像素']))
        for px,py in zip(xs,ys):
            ray=matrix[:3,:3]@np.array([(px+.5-width/2)/focal,(540-py-.5)/focal,-1])
            old=hits(ray,eye,before)
            deck_hits=hits(ray,eye,top)
            floor_hits=hits(ray,eye,pocket)
            assert len(old)and len(deck_hits)==1 and len(floor_hits)
            assert abs(old[0]-deck_hits[0])<1.e-10 and min(floor_hits)>deck_hits[0]
            spot=eye+ray*deck_hits[0]
            edge=ring[1][0]-spot[0]
            assert edge>0 and ring[0][1]<spot[1]<ring[2][1]
            rows.append(dict(镜头=name,像素=[int(px),int(py)],底板实交点米=spot.tolist(),距口沿内侧毫米=round(float(edge*1000),7),旧街面与底板沿射线深度差米=float((old[0]-deck_hits[0])*np.linalg.norm(ray)),新街面最近实交点米=(eye+ray*floor_hits[0]).tolist(),先到='Deck_Interior'))
    result=dict(方法='保留单样本投影中三角形重心坐标外扩 1e−8 的边缘命中。独立用双精度射线，在世界空间不扩边，复查首级余下的每个像素。用 GLB 数据核对首级与另外两级地板为同一位置、同一拓扑。',限制='原投影边缘尚有少量像素因数值精度换序改变。没有据此保证 UE 导入或真机抗锯齿。',原始诊断=sha(EV/'depth_order.json'),安装口=sha(BIN/'mount.json'),首级变化=changes,逐点=rows,几何复核共面面积平方米=0.,三档口沿相同=True)
    print('首级变化',changes,'复查边缘',len(rows),'处，中心距边毫米',[r['距口沿内侧毫米']for r in rows])
    rec(EV/'bed_check.json',result)
if __name__=='__main__':verify()
