"""复现 v007 实走路径，以保存的 24 Hz 时间轴和现有光心为准。生成可追溯的实例映射。"""
from buffer import *
import sys
from math import pi, sin
views=read(SURVEY/'views.json')
cams={x['id']:[x['yaw'],x['pitch']]for x in views['views']}
def travel(route):
    conf=read(Path(sys.argv[1])/(route+'.json'))
    legs=conf['每段起止帧与加减速帧']
    points=np.asarray(conf['折点'])
    knots=[(1,'B'),(51,'G'),(52,'G'),(100,'D'),(154,'H'),(155,'H'),(192,[-67,1]),(280,'J'),(288,'J')]
    if route=='recall':
        knots=[(1,'A'),(9,'A'),(49,'A1'),(52,'A1'),(62,'A1'),(102,'A'),(104,'A'),(166,'F'),(173,'F'),(225,'F1'),(235,'F1'),(285,'F'),(288,'F')]
    def value(v):return cams[v] if isinstance(v,str) else v
    def speed(f,a,b,r):
        dist=b-a-r
        t=min(b-a,max(0,f-a))
        def partial(k):return .5*(k-r/pi*sin(pi*k/r))/dist
        return partial(t) if t<=r else 1-partial(b-a-t) if t>=dist else (t-r*.5)/dist
    records=[]
    for f in range(1,289):
        foot=np.array(points[0],dtype='d')
        for delta,leg in zip(np.diff(points,axis=0),legs):foot+=delta*speed(f,*leg)
        for (i,m),(j,n) in zip(knots,knots[1:]):
            if i<=f<=j:
                a=(f-i)/(j-i)
                facing=np.array(value(m))+(np.array(value(n))-value(m))*a*a*(3-2*a)
                break
        records.append(street(foot+[0.,0.,1.62])+list(facing))
    v=np.linalg.norm(np.diff(np.array(records)[:,:3],axis=0),axis=1)*.24
    print(route,'最高步速',round(v.max(),4),'米每秒')
    assert v.max()<3.651
    return records

def verify_edge():
    a=np.load(SRC/'water_edge.npy')
    edge=np.concatenate([np.load(SRC/('SM_SC_Wave_'+tag+'.npy')) for tag in ('Near','Far')])
    # 装配边点在同一坐标系比较，复查顶点着色时使用的 8 位位移权重。
    unique=np.unique(edge[:,[0,1,2,14,15,16,17]],axis=0)
    errors=[]
    for v in a:
        dist=np.linalg.norm(unique[:,:3]-v[:3],axis=1)
        k=np.argmin(dist)
        errors.append([dist[k],float(abs(round(unique[k,3]*255)-round(v[3]*255)))])
    result=np.max(errors,axis=0)
    print('母面接点',len(a),'最大距离厘米及位移色差级',result)
    return dict(anchorCount=len(a),maxGapCm=result[0],maxWeightDelta=result[1])

def setup():
    index=read(SRC/'kit_index.json')
    groups=read(SRC/'context.json')
    extra=read(SRC/'extra_views.json')
    rig=read(SRC/'people.json')
    if (SRC/'effects.json').exists():
        groups.update(read(SRC/'effects.json'))
    arr=index['instances']
    for group,model in groups.items():
        arr.append(dict(id=group,mesh=model['mesh'],pos=model['pivot'],yaw=0.,group=group))
    for p in rig:
        arr.append(dict(id=p['name'],mesh='SK_'+p['name'],pos=p['pivot'],yaw=0.,group='Actor'))
    # 对照尺与街景分开。补看机位不进入固定玩家镜头统计。
    extra.extend([dict(id='Gauge',eye=[-960.,390.,380.],yaw=3.,pitch=-14.),
        dict(id='Detail',eye=[1380.,-1125.,178.],yaw=-64.,pitch=-4.),
        dict(id='Water',eye=[6470.,-1815.,3420.],yaw=-19.,pitch=25.)])
    names=[item['id'] for item in arr]
    assert len(set(names))==len(names)
    write(SURVEY/'layout.json',dict(actors=arr,ground=travel('arrival'),upper=travel('recall'),more=extra))
    write(SRC/'assembly.json',dict(instances=arr,edge=verify_edge(),basis='GLB (-z,x,y) × 100，实例 (y,x,z) × 100，偏航取 -angleZ，光心直接取 eye。',
        mapping={**index['models'],**groups},people=rig,textures=index['textures'],materials=index['materials']))

setup()
