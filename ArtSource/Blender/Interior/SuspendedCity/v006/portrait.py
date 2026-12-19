"""角色面部放样与束发。两人共用骨架坐标，颌形、眼睑和发束分别设计。"""
from gesture import *
from math import exp,sqrt,atan2
def build(who,r,j):
    group('Faces_'+who)
    clerk=who=='Clerk'
    skin='skin' if clerk else 'tan'
    hair='hair' if clerk else 'raven'
    lock='umber' if clerk else 'hairHi'
    def fix(o):return bind(o,r,'Head')
    def N(k):return who+'_'+k
    pivot=j['Head'][0]
    rot=j['Head'][2].to_3x3()@Matrix.Rotation(-pi/2,3,'X')
    def p(x,y,z):
        return pivot+rot@V((x,y,z))
    def oval(name,center,rr,m,tilt=0):
        o=ball(N(name),(0,0,0),rr,m,24)
        o.data.transform(Matrix.Translation(p(*center))@rot.to_4x4()@Matrix.Rotation(tilt,4,'X'))
        return fix(o)
    def stroke(key,pts,width,m,flat=1,axis=X,sm=1):
        o=sweep(N(key),[p(*t) for t in pts],width,m,10,flat,rot@axis)
        return fix(subdiv(o,sm) if sm else o)
    # 下巴、口轮匝肌、颧弓、眉弓与额头，各高度使用真实截面。
    rings=[(-.041,.066,.012,.014),(-.038,.051,.038,.033),(-.032,.042,.051,.043),(-.02,.029,.065,.055),
           (-.008,.015,.080,.061),(.01,.002,.095,.068),(.022,-.004,.101,.072),(.034,-.008,.106,.075),
           (.04,-.009,.108,.076),(.046,-.009,.109,.077),(.051,-.01,.110,.078),(.059,-.011,.111,.079),
           (.069,-.01,.109,.079),(.077,-.009,.107,.079),(.084,-.01,.108,.08),(.095,-.01,.11,.082),
           (.112,-.01,.108,.083),(.131,-.014,.106,.084),(.154,-.014,.094,.077),(.173,-.015,.073,.062),
           (.184,-.017,.056,.046),(.193,-.016,.022,.024),(.194,-.016,.008,.01)]
    if not clerk:
        rings=[(z,c-.004*max(0,1-z/.09),rx,ry*(1+.128*max(0,min(1,1-z/.079)))) for z,c,rx,ry in rings]
    def shape(y,z):
        sy=abs(y)
        cheek=.0031*exp(-((sy-.041)/.023)**2-((z-.044)/.025)**2)
        el=-.0055*exp(-((sy-.032)/.018)**2-((z-.073)/.012)**2)
        brow=.0028*exp(-((sy-.034)/.035)**2-((z-.091)/.01)**2)
        tip=(.0149 if clerk else .0113)*exp(-(y/(.011 if clerk else .014))**2-((z-.044)/.0105)**2)
        ridge=(.012 if clerk else .009)*exp(-(y/.0093)**2-((z-.057)/.025)**2)
        ala=.0098*exp(-((sy-.012)/.0065)**2-((z-.041)/.0074)**2)
        lips=.0037*exp(-(y/.027)**2-((z-.011)/.009)**2)
        return cheek+el+brow+tip+ridge+ala+lips
    def cranium(a,z,c,rx,ry):
        v=cos(a)
        y=sin(a)*ry
        x=c+v*rx
        if v>0:
            x+=v*(1-v)*.026+shape(y,z)
        return (x,y,z)
    def surf(y,z):
        for row,nxt in zip(rings,rings[1:]):
            if row[0]<=z<=nxt[0]:
                t=(z-row[0])/(nxt[0]-row[0])
                c,rx,ry=[a+(b-a)*t for a,b in zip(row[1:],nxt[1:])]
                v=sqrt(max(0,1-(y/ry)**2))
                return c+v*rx+v*(1-v)*.026+shape(y,z)
    fix(subdiv(loft(N('Profile'),[[p(*cranium(tau*k/100,*args)) for k in range(100)] for args in rings],skin,0,True),2))
    for s in (-1,1):
        oval('Ear',(-.016,s*.076,.048),(.016,.011,.031),skin,-s*.18)
        stroke('Helix',[(-.008,s*.08,.067),(-.015,s*.087,.078),(-.031,s*.087,.073),(-.032,s*.086,.049),(-.017,s*.084,.023),(-.008,s*.082,.035)],
            [.0012,.0025,.0037,.0029,.0023,.0012],skin,.9,Y)
        oval('Concha',(-.015,s*.086,.05),(.007,.002,.013),'lid',-.22*s)
        if not clerk:oval('Stud',(-.015,s*.084,.025),(.004,.003,.004),'brass')
        oval('Nostril',(surf(.011,.038),s*.011,.038),(.0023,.0026,.0014),'lid')
        # 弯曲眼白限定在睑裂以内，虹膜随局部曲率收口。
        def eye_pt(u,v):
            y=s*(.032+.0165*u)
            z=.072+.002*u+(.0042 if v>0 else .0036)*v
            return (surf(y,z)+.0016+.0034*(1-u*u)*(1-v*v),y,z)
        poly=[]
        for l in range(13):
            u=(l-6)/6.02
            h=1-u*u
            poly.append([p(*eye_pt(u,h*(k-3)/3)) for k in range(7)])
        verts=[x for row in poly for x in row]
        ids=[(i*7+k,i*7+k+1,i*7+k+8,i*7+k+7)for i in range(12)for k in range(6)]
        eye=mesh(N('Eye'),verts,ids,'eye',0,True)
        eye.modifiers.new('LidDepth','SOLIDIFY').thickness=.0003
        fix(eye)
        for key,width,depth,m in [('Iris',.0053,.00045,'coffee'),('Pupil',.003,.00077,'ink')]:
            loops=[]
            for scale in (1,.68,.22,.01):
                rr=[]
                for k in range(24):
                    a=tau*k/24
                    u=-.1+scale*width*cos(a)/.0165
                    v=max(-.99*(1-u*u),min(.99*(1-u*u),-.3+scale*width*sin(a)/.0041))
                    x,y,z=eye_pt(u,v)
                    rr.append(p(x+depth,y,z))
                loops.append(rr)
            fix(loft(N(key),loops,m,0,True))
        a,b,c=eye_pt(-.21,.18)
        oval('Glint',(a+.001,b,c),(.00065,.00082,.00086),'cream')
        uu=[-.99,-.78,-.42,0,.45,.8,1,1.11]
        top=[eye_pt(u,1-u*u) for u in uu]
        stroke('Lid',[(x+.0007,y,z)for x,y,z in top],[.0004,.0011,.0012,.00132,.0015,.00155,.001,.00018],hair)
        stroke('Lower',[(x+.0008,y,z-.0007)for x,y,z in [eye_pt(u,u*u-1)for u in uu[:-1]]],[.0004,.00094,.00085,.0007,.001,.0012,.0004],skin)
        stroke('Fold',[(surf(y,z+.0037)+.0002,y,z+.0037)for x,y,z in top[:-1]],[.00015,.0004,.00035,.00035,.00047,.0005,.00012],'lid')
        line=[(.013,.092),(.019,.093),(.032,.096 if clerk else .093),(.047,.098),(.055,.095),(.06,.091)]
        stroke('Brow',[(surf(y,z)+.0007,y*s,z) for y,z in line],[.0009,.0024,.0031,.0029,.0017,.0001],hair,1.32)
    for key,dz,width,m in [('UpperLip',.0028,.003,'lips'),('LowerLip',-.0029,.0038,'lips'),('Mouth',.0001,.00092,'lid')]:
        pts=[]
        sizes=[]
        for i in range(-7,8):
            u=i/7
            y=u*.024
            scl=1-u*u
            z=.011+(.004 if clerk else .003)*u*u+dz*scl+(.001*exp(-((abs(u)-.25)/.15)**2) if dz>0 else 0)
            pts.append((surf(y,z)+(.003 if key=='Mouth' else .00016)*scl,y,z))
            sizes.append(width*(.1+.9*scl))
        stroke(key,pts,sizes,m)
    # 从发际到发顶的曲面；侧发束绕耳后汇入发髻。
    def cap(t,a):
        c=cos(a)
        rim=(.017+(.112 if clerk else .128)*max(0,c)**1.75-.029*max(0,-c)+.011*sin(a*4+(.5 if clerk else 3))*max(0,c)**4+.065*exp(-((c+.078)/.46)**2))
        edge=math.acos(max(-1,min(1,(rim-.087)/.13)))
        u=(1-t)*edge
        return (-.015+.127*sin(u)*c-.012*t,.098*sin(u)*sin(a),.087+.13*cos(u))
    rows=[]
    for t in [0,.016,.12,.22,.35,.5,.67,.81,.93,.988]:
        rows.append([p(*cap(t,tau*k/48)) for k in range(48)])
    rows.insert(0,[p(x*.86,y*.87,z+.012) for x,y,z in [cap(0,tau*k/48) for k in range(48)]])
    fix(subdiv(loft(N('Crown'),rows,hair,0,True)))
    for side in [-1,1]:
        for q in range(8):
            a=((.044+q*.186) if clerk else (.046+q*.207))*side
            sweepback=[cap(t,a+(side if clerk else 1)*t*.68) for t in [0,.066,.144,.28,.46,.64,.77]]
            stroke('Comb',sweepback,[.0003,.007,.012,.016,.012,.009,.001],lock if q in (1,5) else hair,.39,Y)
        for q in range(4):
            a=side*(.84+.24*q)
            pts=[cap(t,a+(2.8*side-a)*t) for t in [-.036,.03,.13,.23,.46,.55,.61]]
            stroke('Sweep',pts,[.0006,.009,.013,.016,.014,.011,.003],hair,.63,Z)
        stroke('Curl',[(.056,side*.072,.157),(.066,side*.085,.122),(.058,side*.089,.091),(.041,side*.091,.062),(.05,side*.082,.038),(.057,side*.077,.026)],
            [.008,.011,.009,.005,.002,.0003],hair,.64,Y)
    if clerk:
        oval('Bun',(-.136,0,.072),(.063,.063,.058),hair)
        for i in range(6):
            a=tau*i/6
            strand=[(-.138+.058*cos(t),(.06*sin(t))*cos(a),.072+.06*sin(t)*sin(a))for t in [0,.43,.91,1.55,2.18,2.83,3.13]]
            stroke('Twist',strand,[.003,.016,.02,.017,.015,.01,.003],lock if i%3==1 else hair,.45,Y if abs(cos(a))<.7 else Z)
        stroke('Barrette',[(-.132,-.069,.091),(-.133,-.05,.113),(-.13,-.011,.133),(-.118,.043,.118)],.0032,'brass')
    else:
        stroke('Tie',[(-.09,0,.148),(-.157,-.008,.16),(-.184,0,.113),(-.18,.035,.026),(-.176,.026,-.058),(-.213,.01,-.11)],
            [.036,.044,.05,.046,.032,.006],hair,.86,Y)
        for i in range(6):
            y=(i-2.5)*.014
            stroke('Tail',[(-.12,0,.158),(-.171,y,.162),(-.203,y,.11),(-.201,y+.031,.023),(-.19,y+.026,-.067),(-.222,y+.011,-.107+i*.007)],
                [.001,.014,.018,.017,.01,.001],lock if i%3==1 else hair,.68,Y)
        stroke('Loop',[(-.12,.042*cos(tau*i/24),.15+.037*sin(tau*i/24))for i in range(25)],.007,'russet')
    look('Face'+who,tuple(p(.524,-.196,.071)),tuple(p(.01,0,.071)),34)
    look('Profile'+who,tuple(p(.11,.54,.055)),tuple(p(-.03,0,.054)),34)
