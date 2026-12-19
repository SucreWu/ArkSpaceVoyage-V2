"""旧右梯与固定的近街行走区域有交叠。在本版近街内将其改为折返，Y 36 米外保留原来的一跑。"""
from stoop import partition
from living import *

def east_cut():
    from blockmesh import pieces,join
    key='SM_CT_East'
    report=dict(original=key,cut=dict(x=[14.5,22.],y=[32.25,36.],z=[0.,4.5]))
    slots=[]
    for k,v,t in pieces(key):
        xyz=v[t,:3]*.01
        a=xyz.min(1);b=xyz.max(1)
        if k=='M_CT_Wall':
            pick=(a[:,1]<22.001)&(a[:,0]>32.23)&(b[:,0]<=37.001)&(a[:,0]<36.)&(b[:,2]<4.51)
            assert pick.sum()>500
            assert a[pick,1].min()>=14.49 and b[pick,1].max()<=22.001
            # 与 Y 36 平面相交的踏面只截断近侧。远侧顶点、法线、位置和插值保持。
            tris=[];pts=[]
            for f in t[pick]:
                _,outside=partition([v[j].astype('f8') for j in f],0,3600.,1)
                for j in range(1,len(outside)-1):
                    q,r,s=outside[0],outside[j],outside[j+1]
                    if np.linalg.norm(np.cross(r[:3]-q[:3],s[:3]-q[:3]))<.0002:continue
                    tris.append([len(pts),len(pts)+1,len(pts)+2])
                    pts.extend([q,r,s])
            vv=np.array(pts,'<f4')
            for i in (3,6):vv[:,i:i+3]/=np.maximum(1e-8,np.linalg.norm(vv[:,i:i+3],axis=1,keepdims=True))
            assert vv[:,0].min()>=3600.
            p,ids=join([(v,t[~pick]),(vv,np.array(tris,'<u4'))])
            live,lookup=np.unique(ids.reshape(-1),return_inverse=True)
            p=p[live];ids=lookup.reshape((-1,3))
            report.update(replaced=int(pick.sum()),inserted=len(tris),difference=len(tris)-int(pick.sum()))
        else:
            p,ids=v,t
        slots.append((k,p,ids))
    capture=emit('SM_TE_Landing',slots)
    for e,(_,vs,fs) in zip(capture['parts'],slots):
        pts=vs[fs,:3]
        empty=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)==0.
        e['sourceTriangles']=e['triangles']
        e['oldDegenerates']=int(empty.sum())
        e['triangles']-=e['oldDegenerates']
    assert sum(s['triangles'] for s in capture['parts'])==read(SRC/'ue_load.json')[key]['triangles']+report['difference']
    report.update(capture);report['sourceSha']=sha(GEO/(key+'.d7m'))
    write(SRC/'east_cut.json',report)
    print('仅收回右梯的近街段，远侧楼梯面保留',report['replaced'],report['inserted'])

def rails(c,a,b):
    a,b=Vector(a),Vector(b)
    for t in (.025,.493,.975):
        p=a.lerp(b,t)
        c.rod('Graphite',p-Vector((0,0,.17)),p+Vector((0,0,.972)),.045,6)
        c.rod('Titanium',p-Vector((0,0,.175)),p+Vector((0,0,.19)),.069,6)
    for z in (.39,.683,.917):
        c.strut('Titanium',a+Vector((0,0,z)),b+Vector((0,0,z)),.038,.038,(1,0,0))
    c.rod('Handrail',a+Vector((0,0,.997)),b+Vector((0,0,.997)),.061,8)

def flights(c):
    # 现有角色控制器的最远地面点为 X 19.5，Y 35.75。外侧缘保留至少一个 0.25 米的角色半径。
    b=c.box
    c.part('End_Cheek')
    # 沿恰好 36 米处封合原来阶梯的切口。用竖向接缝连续的面贴合踏步，不向边界外增建。
    for i in range(25):
        x=14.5+i*.3
        h=(i+1)*.18
        c.panel('Bone',[(x,36.,.0),(x+.3,36.,.0),(x+.3,36.,h-.044),(x,36.,h-.044)])
        c.panel('Sage',[(x,36.,h-.044),(x+.3,36.,h-.044),(x+.3,36.,h),(x,36.,h)])
    c.part('Tree_Stair',(32.89,1.87),1.48)
    # 两跑分别 13 级、12 级。中间转台接缝在第二跑扶手下面。
    start=32.083
    mid=35.002
    total=4.5
    x0=19.91;x1=20.951;x2=22.007
    step1=(mid-start)/12.
    step2=(mid-32.77)/11.
    for i in range(12):
        z=.18*(i+1)
        f=start+i*step1
        b('Ceramic',x0,x1,f,f+step1,.012,z-.043)
        b('Bone',x0-.016,x1,f-.021,f+step1,z-.044,z,.011,1)
        b('Sand',x0+.073,x1-.058,f-.018,f+.032,z-.003,z+.003)
    b('Graphite',x0,x2,mid,35.993,.0,2.302)
    b('Chalk',x0-.019,x2,mid-.017,35.998,2.296,2.34,.018,2)
    for i in range(11):
        z=2.34+.18*(i+1)
        f=mid-i*step2
        b('Ceramic',x1,x2,f-step2,f,.008,z-.044)
        b('Bone',x1,x2,f-step2,f+.012,z-.046,z,.013,1)
        b('Sand',x1+.057,x2-.037,f-.041,f+.006,z-.003,z+.004)
    b('Bone',x1,x2,32.026,32.77,.0,total-.052,.061,2)
    b('Ceramic',x1,21.999,32.023,32.788,total-.066,total,.043,2)
    c.part('Steps_Posts')
    rails(c,(19.884,start+.011,.137),(19.884,mid,2.32))
    rails(c,(x1,mid,2.329),(x1,32.775,4.477))
    rails(c,(x2-.081,mid,2.326),(x2-.081,32.739,4.475))
    rails(c,(19.884,mid-.023,2.34),(19.884,35.914,2.34))
    rails(c,(x1,32.816,4.49),(x1,32.087,4.49))
    c.strut('Petrol',(x0-.022,start,.029),(x0-.022,mid,2.209),.071,.221,(1,0,0))
    c.strut('Petrol',(x1,mid,2.201),(x1,32.753,4.309),.068,.282,(1,0,0))
    b('Petrol',x1-.016,x1+.056,32.086,32.734,.037,4.33,.053,1)
    for h in (.536,1.416,2.295,3.19):
        b('Titanium',x1-.049,x1+.039,32.19,32.621,h,h+.168,.056)
    b('Graphite',x0-.084,x0+.157,32.063,32.413,.006,.669,.084)
    b('Milk',x0-.086,x0-.037,32.132,32.352,.334,.587,.035)
    # 转台的迎街侧护栏。最外沿为 X 19.80 米。
    b('Titanium',x1-.026,x1+.051,32.046,32.157,4.431,5.495)
    b('Handrail',x1-.039,22.088,32.04,32.151,5.434,5.532,.026,1)
    for z in (4.684,4.971,5.253):
        b('Graphite',x1,22.103,32.069,32.107,z,z+.043)
    b('Graphite',22.005,22.115,32.03,32.145,4.47,5.493)

def handguard(c):
    # 留在分界线处的一跑。让内侧立面顺着连续坡度抬起，外侧不向远街挤占空间。
    c.part('Stringer',(36.,2.4),2.5)
    def panel(x1,x2,z1,z2,base,top,col):
        c.panel(col,[(x1,36.,z1+base),(x2,36.,z2+base),(x2,36.,z2+top),(x1,36.,z1+top)])
    for j in range(25):
        x=14.5+.3*j;h=(j+1)*.18
        c.panel('Sage',[(x,36.,h),(x+.3,36.,h),(x+.3,36.,h+.183),(x,36.,h+.003)])
    for i in range(10):
        x1=14.5+.75*i;h1=(x1-14.5)*.60+.198
        x2=x1+.75;h2=h1+.45
        panel(x1,x2,h1,h2,-.015,.168,'Sage')
        panel(x1,x2,h1,h2,.168,.267,'Graphite')
        panel(x1,x2,h1,h2,.284,.369,'Titanium')
        panel(x1,x2,h1,h2,.447,.484,'Graphite')
        panel(x1,x2,h1,h2,.68,.723,'Graphite')
        panel(x1,x2,h1,h2,.868,.921,'Graphite')
        panel(x1,x2,h1,h2,.92,1.019,'Handrail')
        if i%2==0:
            xx=x1+.073;hh=h1+.041
            panel(xx,xx+.064,hh,hh+.038,.266,.918,'Bronze')
    # 横向檐口从可行走净高以上才有内伸厚度。落地投影仍在原台边外。
    c.rod('Handrail',(15.792,35.946,1.936),(21.982,35.946,5.65),.052,8)
    for x in (16.164,17.663,19.162,20.663,21.913):
        z=(x-14.5)*.6
        c.rod('Graphite',(x,35.939,max(1.922,z+.19)),(x,35.939,z+1.189),.045,6)
    # 折返台下的通风面朝向归途，背后是侧壁，不占用行走区。
    with c.shift(19.911,35.947,0.,180):
        blind(c,0.,.09,.823,.384,1.895,10)
    # 斜撑脚跟原梁的后缘联成一处，避免从树下看到断开的悬挑。
    for y in (23.327,28.467):
        c.box('Basalt',22.374,23.068,y-.112,y+.112,4.089,4.562,.041,1)
