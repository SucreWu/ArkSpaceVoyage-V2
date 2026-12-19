"""从 GLB 读取实际安装角点。仅给独立装配的街面外观留槽，通行表与原 GLB 都保持不变。"""
from decode import *
def deck(model,ins):
    original=[]
    for record in model['lod']:
        file=BIN/record['uri']
        assert record['sha256']==sha(file)
        meta=read(file.with_suffix('.json'))
        doc,prims,_=read_glb(file)
        p,indices=prims[0]
        n,m,t=meta['parts'][0]
        assert n=='Deck_Interior'and t==12 and m=='graphite'
        assert ins['angleZ']==0
        base=p['POSITION'][indices[:t]]+np.array(ins['translation'],np.float32)
        corners=np.unique(base.reshape(-1,3),axis=0)
        assert corners.shape==(8,3)
        cap=base[(base[:,:,2]==0).all(axis=1)]
        assert cap.shape==(2,3,3) and np.all(np.cross(cap[:,1]-cap[:,0],cap[:,2]-cap[:,0])[:,2]>0)
        original.append(cap)
        assert np.array_equal(original[0],cap)
    return original[0]
def make():
    instances=read(BIN/'instances.json')
    i=next(k for k in instances['instances']if k['model']=='Kiosk_Frame')
    m=next(k for k in instances['models']if k['id']=='Kiosk_Frame')
    assert len(m['lod'])==3
    top=deck(m,i)
    hood=next(r[5]for r in SURVEY['对象']if r[0]=='Walk_Street')
    assert hood==[[-22.,22.],[-36.,144.],[-.45,0.]]
    (x0,x1),(y0,y1),(bottom,z)=hood
    a,b,_=top.min((0,1));d,e,_=top.max((0,1))
    def ring(x,y,X,Y,H):return [(x,y,H),(X,y,H),(X,Y,H),(x,Y,H)]
    pts=np.asarray([*ring(x0,y0,x1,y1,bottom),*ring(x0,y0,x1,y1,z),*ring(a,b,d,e,z),*ring(a-.002,b-.002,d+.002,e+.002,-.020)],np.float32)
    assert set(map(tuple,pts[8:12]))==set(map(tuple,top.reshape(-1,3)))
    tri=[(0,2,1),(0,3,2),(12,13,14),(12,14,15)]
    for offset in [0,4,8]:
        for i in range(4):
            j=(i+1)%4
            tri.extend([(offset+i,offset+j,offset+4+j),(offset+i,offset+4+j,offset+4+i)])
    faces=np.array(tri,np.int32)
    edges=Counter((int(i),int(j))for f in faces for i,j in zip(f,np.roll(f,-1)))
    assert len(edges)==84 and all(n==1 and edges[(j,i)]==1 for (i,j),n in edges.items())
    geom=pts[faces].astype(np.float64)
    areas=np.cross(geom[:,1]-geom[:,0],geom[:,2]-geom[:,0])/2
    assert np.linalg.norm(areas,axis=1).min()>1.e-8
    volume=float(np.sum(areas*geom[:,0])/3)
    assert 0<volume<(x1-x0)*(y1-y0)*(-bottom)
    surface=(geom[:,:,2]==0).all(axis=1)
    square=float((float(d)-float(a))*(float(e)-float(b)))
    assert abs(areas[surface,2].sum()+square-(x1-x0)*(y1-y0))<1.e-7
    table=dict(用途='只给第 52 帧装配外观挖槽。没有增加通行障碍或改变用户地图。原街面仍保留作支撑，显示时隐去。层号与支撑查 walk.json。',原型='Kiosk_Frame',接合件='Deck_Interior',支撑='Walk_Street',视觉副本='Street_Pocket',最高面Z米=0.,底板米=.013,凹槽深米=.020,槽底每侧外放米=.002,三档共用口沿=pts[8:12].tolist(),原重合面积平方米=square,侧壁说明='口沿和底板共享四个边点。侧壁向下向外退让，避免与底板垂直面共面。',技术复验=dict(下沉台基立方米=volume,闭合边数=len(edges)//2,上表面积加盖板平方米=float(areas[surface,2].sum()+square)),输入=[dict(uri=a['uri'],sha256=a['sha256'])for a in m['lod']],通行表摘要=sha(BIN/'walk.json'),单位='米，Blender 原始世界坐标。仅供检查，禁止作为整街游戏网格。',脚本=sha(Path(__file__)))
    return pts,faces,table
if __name__=='__main__':
    p,f,o=make()
    print('几何复查',p[8:12],o['技术复验'])
