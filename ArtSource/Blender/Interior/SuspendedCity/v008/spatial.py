"""输出场景交换表，同时把镜头、地面与双层闭环独立算一遍。"""
from decode import *
def all_meta(base=BIN):
    return [read(p)for p in sorted((base/'Meshes').rglob('*.json'))]
def instances():
    assets=defaultdict(list)
    for m in all_meta():assets[m['key']].append(m)
    models=[];placements=[]
    for key,values in sorted(assets.items()):
        levels=sorted(values,key=lambda t:t['lod'])
        ref=levels[0]
        assert all(m['instances']==ref['instances'] and m['origin']==ref['origin'] for m in levels)
        assert [m['lod']for m in levels]==([0] if key=='Measure' else [0,1,2])
        models.append(dict(id=key,mesh=ref['mesh'],category=ref['group'],motion=ref['motion'],pivot=ref['description'],sourceOrigin=ref['origin'],collision=ref['collision'],lod=[dict(level=m['lod'],uri=m['uri'],sha256=m['sha256'],slots=m['materials'],bounds=m['bounds'],triangles=m['triangles'])for m in levels]))
        for ins in ref['instances']:
            p=ins['translation']
            placements.append(dict(ins,model=key,unitScale=[1,1,1],gltfTranslation=gl(np.array(p)).tolist(),streetCm=[p[1]*100,p[0]*100,p[2]*100],sourceCollection=ref['group'],included=key!='Measure'))
    assert len({k['id']for k in placements})==len(placements)
    return dict(version='v008',units='m',coordinate='米制 +X 右、+Y 沿街、+Z 向上。angleZ 绕 +Z 逆时针角度，先旋转后加 translation。GLB 顶点已局部化。',conversion='GLB (x,z,-y)，gltfTranslation 与它同系。街道局部厘米 (100y,100x,100z) 仅为候选，尚未在 UE 试导，禁止对已换轴的位置重复换算。',policy='同一件各级只选一份。标尺两个实例独立查看，装配时关闭。远级省掉活动细节，交互前切首级。',models=models,instances=placements)
def cameras():
    data=[]
    for item in CFG['对照机位']+CFG['补看机位']:
        c=SURVEY['相机']['Cam_'+item['id']]
        m=np.array(c['矩阵'])
        f=m[:3,3]
        pitch=np.degrees(np.arcsin(-m[2,2]))
        yaw=np.degrees(np.arctan2(-m[0,2],-m[1,2]))
        err=[np.max(abs(f-item['eye'])),np.max(abs(f-item['foot']-[0,0,1.62])),abs(pitch-item['pitch']),abs((yaw-item['yaw']+180)%360-180),abs(c['水平视场度']-88)]
        assert max(err)<.001,(item['id'],err)
        data.append(dict(item,role='固定' if item in CFG['对照机位']else '补看',matrixWorld=c['矩阵'],sensorMm=c['传感器宽'],focalMm=c['焦距毫米'],hfovDeg=c['水平视场度'],clip=c['近远'],deviations=np.round(err,9).tolist()))
    return dict(units='m',frame=52,angle='朝 +Y 为零，向右为正，俯仰向上为正。eye 是最终光心。matrixWorld 逐行，视线取负第三列。',views=data,formats=[dict(width=1920,height=1080,horizontalDeg=88,verticalDeg=2*np.degrees(np.arctan(np.tan(radians(44))*9/16))),dict(width=2400,height=1080,horizontalDeg=88,verticalDeg=2*np.degrees(np.arctan(np.tan(radians(44))*9/20)))],wide=['A','B','G'],anchors=CFG['候选锚点'],people=[dict(id='Clerk',foot=[-14.80,15.95,0]),dict(id='Guest',foot=CFG['相机复核']['取餐人脚底'])],bagCenter=CFG['相机复核']['交接点'],notes='脚底与眼高误差分别以米计。其后是俯仰、朝向、水平视场的绝对误差，角度制。展示镜头不在本表。')
def glb_top():
    p=BIN/'Meshes/SM_SC_Home_Bay.glb'
    doc,prim,_=read_glb(p)
    meta=read(p.with_suffix('.json'))
    # 同一槽内三角顺序沿用分件列表，通过原型级摘要确认来源。
    assert sha(p)==meta['sha256']
    out={};offset=0
    slot=[m['name']for m in doc['materials']].index('M_SC_Home_Bay_Body')
    a,ix=prim[slot]
    for k,mat,n in meta['parts']:
        if mat in ('glass','laminate'):continue
        f=ix[offset:offset+n];offset+=n
        if k.startswith(('Walk_','Home_Guide','Home_Threshold')):
            pts=a['POSITION'][np.unique(f)]+np.asarray(meta['origin'])
            lo,hi=limits(pts)
            if k=='Walk_Inset':continue
            out[k]=dict(id=k,role='floor',layer='Street',z=hi[2],outline=[[[lo[0],lo[1]],[hi[0],lo[1]],[hi[0],hi[1]],[lo[0],hi[1]]]],bounds=[lo,hi],source='SM_SC_Home_Bay')
    assert len(out)==8 and offset==len(ix)
    return out
def walking():
    f=read(EV/'foundation.json')
    actor=CFG['路线复核']
    pos={**CFG['候选锚点'],**{x['id']:x['foot']for x in CFG['对照机位']+CFG['补看机位']}}
    route={**CFG['候选路线'],'街侧绕行':actor['街侧绕行']}
    steps={name:[pos[k]if isinstance(k,str)else k for k in row] for name,row in route.items()}
    panels={}
    delta=0
    for k,v in f['顶面'].items():
        v['source']='SC_Light'
        v['layer']='Cab'if k=='Car_Floor'else 'Lookout'if k=='Lookout_Deck'else 'Street'
        v['plane']='水平面'
        panels[k]=v
    for k,p in glb_top().items():
        delta=max(delta,float(np.max(np.abs(np.asarray(p['bounds'])-np.asarray(panels[k]['bounds'])))))
        p['plane']='水平面'
        panels[k]=p
    assert delta<.00001
    safeguards=[
        dict(id='Kiosk',layer='Street',shape='box',xy=[-19,13,-14,19],entry='营业面在 +X。后厨墙沿 Y=19，单开口 X −18.40 至 −17.35，营业态员工专用，访客代理绕行。'),
        dict(id='Tree',layer='Street',shape='disc',center=[12,25],radius=3.0),
        dict(id='HomeS',layer='Street',shape='box',xy=[-22.64,12,-22,18.8]),
        dict(id='HomeN',layer='Street',shape='box',xy=[-22.64,21.2,-22,24]),
        dict(id='HomeClosing',layer='Street',shape='box',xy=[-22.46,18.8,-22.19,21.2],when='闭合或运动'),
        dict(id='Guard',layer='Lookout',shape='line',poly=[[-25.26,4.445],[-18,6.84]],height=1.18),
        dict(id='Shaft',layer='Both',shape='box',xy=[-36,4,-32,8],when='相应层未到站或未完全开门'),
        dict(id='Gates',layer='Both',shape='line',poly=[[-31.96,4.55],[-31.96,7.45]],when='相应层未到站或未完全开门')]
    return dict(unit='m',bodyRadius=actor['代理半径'],clearHeight=actor['代理净高'],speedMps=3.65,pointSpacing=.1,heightTolerance=.003,planes=list(panels.values()),blockers=safeguards,gate=dict(streetZ=0,upperZ=18,footXY=[-34,6],doorY=[4.55,7.45],stateSamples=f['换层采样'],states='首层全开才可从街面入轿。两层门闭锁后只跟随轿底，不再查询同 XY 的静态楼板。到站且对应层完全开门才切回固定面。返程反向验证。',source='v007 上行 288 帧。双向联动另见 v006/clearance.json。'),reserved='D06、D08 仅给出返回街心的同层折点。街道范围外的连通和碰撞不纳入本轮。',routes=steps,labels=route,policy='地面支撑和限制边分列。代理不从灯具、五金或玻璃构造自动生成。所有路线按门开启、靠站放行状态测量。后台通道权限待定，保留街侧绕行。',directDelta=delta)
def inside(xy,poly):
    # 计入与边相接的点，防止门槛与楼板接触线被误判为孔洞。
    edge=np.zeros(len(xy),bool)
    inner=np.zeros(len(xy),bool)
    for a,b in zip(poly,poly[1:]+poly[:1]):
        d=np.asarray(b)-a
        r=xy-a
        u=np.clip((r@d)/np.dot(d,d),0,1)
        edge|=np.linalg.norm(r-u[:,None]*d,axis=1)<.00001
        if abs(d[1])>1e-9:
            inner^=((a[1]>xy[:,1])!=(b[1]>xy[:,1]))&(r[:,0]<d[0]*r[:,1]/d[1])
    return edge|inner
def audit(w):
    feet=[];names=[];rows=Counter();lens=Counter()
    for name,line in w['routes'].items():
        for k,(p,q) in enumerate(zip(line,line[1:])):
            if p[2]!=q[2]:
                assert p[:2]==q[:2]==w['gate']['footXY']
            n=int(np.ceil(np.linalg.norm(np.subtract(q,p))/w['pointSpacing']))
            if not n:continue
            rows[name]+=2
            lens[name]+=float(np.linalg.norm(np.subtract(p[:2],q[:2])))
            for a,b in [(p,q),(q,p)]:
                feet.extend(np.linspace(a,b,n+1));names.extend([name+'/'+str(k)]*(n+1))
    pts=np.asarray(feet)
    a=np.arange(8)*pi/4
    delta=np.vstack([np.zeros(3),w['bodyRadius']*np.stack([np.cos(a),np.sin(a),np.zeros(8)],axis=1)])
    r=(pts[:,None,:]+delta[None,:,:]).reshape(-1,3)
    elevated=(r[:,2]!=0)&(r[:,2]!=18)
    supported=np.zeros(len(r),bool)
    hit=Counter()
    for field in w['planes']:
        who=field['id']
        near=(abs(r[:,2]-field['z'])<w['heightTolerance'])&~elevated
        if field['layer']=='Cab':near[:]=True
        ids=np.flatnonzero(near & ~supported)
        for poly in field['outline']:
            found=inside(r[ids,:2],poly)
            supported[ids[found]]=True
            if found.any():hit[who]+=int(found.sum())
    absent=np.flatnonzero(~supported)
    # 限制边单独看点到箱体或折线的平面距离。这里对开着的门和随行轿厢不设阻挡。
    checks={}
    for wall in w['blockers']:
        if 'when'in wall:continue
        pos=pts[pts[:,2]==(18 if wall['layer']=='Lookout'else 0),:2]
        if wall['shape']=='box':
            x,y,u,v=wall['xy']
            gap=np.linalg.norm(pos-np.clip(pos,[x,y],[u,v]),axis=1)
        elif wall['shape']=='disc':gap=np.linalg.norm(pos-wall['center'],axis=1)-wall['radius']
        else:
            a,b=map(np.asarray,wall['poly'])
            t=np.clip((pos-a)@(b-a)/np.dot(b-a,b-a),0,1)
            gap=np.linalg.norm(pos-a-t[:,None]*(b-a),axis=1)
        checks[wall['id']]=[round(float(gap.min()-w['bodyRadius']),5),int(np.count_nonzero(gap<w['bodyRadius']-.0002))]
    names34={'说明':'本段仅对表内路线与支撑面再采样，中心和半径 0.25 米的八个边点，按层选择支撑。往返都计算。仅静态限制边补查半径余量。不是完整游戏通行性检查。','门槛室内外包盒最大偏差米':w['directDelta'],'采样脚位':len(pts),'支撑探针':len(r),'段次':sum(rows.values()),'支撑命中':dict(hit),'无支撑':len(absent),'示例':[[names[i//9],r[i].tolist()]for i in absent[:16]],'固定边最小余米与低于半径数':checks,'路线往返段次':dict(rows),'路线按表正向水平米':dict(lens),'无约束主线行走秒':lens['主线闭环']/w['speedMps'],'未验证':'实时操纵、低帧过门、等待叫梯、下行控制、其他静物及全图碰撞。'}
    return names34
def main():
    out=instances()
    cams=cameras()
    support=walking()
    report=audit(support)
    lights=read(EV/'foundation.json')
    u={'source':lights['来源'],'transform':'世界矩阵逐行，第 52 帧。光强数值取自 Blender，非 UE 设置。','luminaires':lights['灯具'],'exposure':lights['曝光'],'whiteKelvin':6500,'view':lights['视图'],'look':lights['对比'],'note':'陈列灯、檐口、列车等光源在 GLB 外记录。没有把这组灯当成移动版灯光或性能结果。'}
    print('实例',len(out['instances']),'镜头',len(cams['views']),'脚位',report['采样脚位'],'支撑缺失',report['无支撑'],'边界',report['固定边最小余米与低于半径数'])
    if report['无支撑'] or any(v[1] for v in report['固定边最小余米与低于半径数'].values()):
        print(report['示例'][:4])
        raise RuntimeError('先检查支撑表')
    rec(BIN/'instances.json',out);rec(BIN/'cameras.json',cams);rec(BIN/'walk.json',support);rec(BIN/'lights.json',u)
    rec(EV/'walk_check.json',report)
if __name__=='__main__':main()
