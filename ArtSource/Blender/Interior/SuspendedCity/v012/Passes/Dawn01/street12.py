"""近街以北的商廊、遮檐和交通厅。沿同一座台基盖公共平台，采用整条共边截面。"""
from span12 import *

outer=[(-22.4,52.3),(-18.62,52.95),(-15.24,55.45),(-12.85,59.3),(-10.18,66.8),(-7.39,74.1),(-4.61,81.07),(-1.47,88.51),(2.53,95.78),(7.22,102.9),(12.12,109.34),(17.33,115.36),(23.08,121.1),(29.45,126.08),(35.38,129.45),(40.51,131.37)]
inner=[(40.4,132.65),(39.84,124.92),(39.99,117.22),(39.18,110.58),(36.44,104.05),(32.97,97.66),(29.94,90.64),(27.74,83.53),(26.38,75.91),(25.59,67.81),(24.87,58.26),(24.23,50.24),(23.58,41.91)]
blue=['Bay','Tea','Amber','Bay','Bay','-','Tea','Bay','Amber','Linen','Bay','Tea']
warm=['Tea','Linen','Amber','-','Bay','Tea','Tea','Bay','Amber','Linen','-','Bay','Tea','Amber']
def plate(c,points,z,h,col):
    if sum(p[0]*q[1]-p[1]*q[0] for p,q in zip(points,points[1:]+points[:1]))<0:
        points=points[::-1]
    c.prism(points,z,h,paint(col),axis=2)

def backfill(r,c,d,contour,z,h,col):
    pts=[r.pos(t,d,0)[:2] for t in r.st]
    plate(c,pts+contour,z,h,col)

def gallery():
    c=group('Gallery')
    # 门廊原有台板和两端斜撑继续受力，双层立面后退，柜门不伸入前一户。
    r=Run([(-31.78,36.75),(-31.78,52.45)])
    n=r.length
    c.part('Recess')
    r.bar(c,0,n,.16,2.32,.02,8.99,'Shade')
    r.bar(c,0,n,-.07,.31,.0,.44,'Flank')
    r.bar(c,0,n,-.34,.27,3.69,4.14,'Dark')
    r.bar(c,0,n,-.12,.29,7.88,8.94,'Dark')
    for a,b,pat in [(.46,5.20,['Bay','Tea']),(5.69,10.86,['Amber','Linen']),(11.19,15.3,['Bay','Amber'])]:
        r.infill(c,a,b,.17,.58,2.86,pat,2.24,.12)
        r.infill(c,a,b,.17,4.58,2.93,list(reversed(pat)),2.31,.1)
    for t in [.24,5.46,11.,15.5]:
        r.rib(c,t,.42,-.42,.04,-.13,8.96,.57)
    c.part('Loggia')
    r.terrace(c,0,n,-1.69,.6,4.39,.61)
    r.fence(c,.03,n-.08,-1.51,4.39,1.,2.7)
    r.hedge(c,2.36,6.35,-1.43,4.4,.58,.79)
    r.hedge(c,11.33,14.77,-1.43,4.4,.62,.79)
    r.terrace(c,0,n,-.86,.48,8.68,.56)
    r.bar(c,.35,n-.21,-.39,-.29,8.14,8.29,'Linen')
    r.bar(c,.4,n-.29,-1.33,-1.18,3.79,3.92,'Tea')
    c.part('Corner')
    s=Run([(-32.55,52.17),(-22.14,52.17)])
    s.bar(c,0,s.length,.2,4.8,0,9.14,'Dark')
    s.bar(c,0,s.length,-.18,.32,0,.39,'Shell')
    s.infill(c,1.,s.length-.25,.22,.55,2.94,blue,2.52,.15)
    s.infill(c,.53,s.length-.5,.23,4.83,2.82,blue[2:],3.62,.16)
    s.terrace(c,0,s.length,-.77,1.35,4.49,.62)
    s.terrace(c,0,s.length,-1.08,4.12,8.93,.91)
    return c

def promenade():
    r=Run(outer); n=r.length
    c=group('Market')
    c.part('CommonBase')
    backfill(r,c,3.16,[(39.21,141.36),(-12.8,141.32),(-35.32,119.),(-37.55,52.36),(-24.5,52.36)],.01,8.773,'Roof')
    r.bar(c,0,n,.29,3.53,0,8.52,'Dark')
    r.bar(c,0,n,-.39,1.2,.005,.43,'Flank')
    r.bar(c,0,n,-.045,.65,3.72,4.49,'Tin')
    r.bar(c,0,n,-.154,.58,7.62,8.52,'Shade')
    c.part('GlazedBays')
    r.infill(c,.27,n-.26,.285,.61,2.84,warm,3.62,.14)
    r.infill(c,.53,n-.37,.285,4.76,2.46,blue,4.62,.18)
    c.part('Canopy')
    r.terrace(c,0,n,-1.36,.75,4.39,.53,'Flank','Shell')
    r.bar(c,.03,n-.04,-.98,-.865,3.809,3.92,'Tea')
    r.terrace(c,0,n,-2.07,3.35,8.81,1.06)
    r.fence(c,.19,63.84,-1.68,8.81,1.09,3.42)
    r.fence(c,68.48,n-.28,-1.68,8.81,1.09,3.42)
    c.part('Piers')
    for t in [.56,8.83,17.95,27.87,38.28,48.69,59.31,69.68,80.12,90.31,99.3,n-.66]:
        if t>=n-.18:continue
        r.rib(c,t,.89,-.45,.03,-1.25,8.29,1.21,'Shell')
        r.bar(c,t-.54,t+.55,-.62,.5,.02,.64,'Shell')
    c.part('Park')
    for i,(lo,hi) in enumerate([(1.1,7.74),(10.28,16.81),(19.23,29.7),(33.44,39.17),(43.61,51.1),(55.76,62.18),(70.04,74.5),(78.25,85.04),(88.8,96.04),(99.1,n-1.8)]):
        if hi>lo:
            r.hedge(c,lo,hi,-1.38,8.83,[.97,1.32,.84][i%3],1.7)
    return c

def concourse():
    # 右转边界折回右舷。原来直立在弯内的三层住宅改成沿街两层候车廊。
    r=Run(inner); n=r.length
    c=group('Transfer')
    c.part('NorthApron')
    backfill(r,c,3.04,[(41.52,42.04),(44.19,83.07),(44.71,133.53)],.01,8.917,'Roof')
    r.bar(c,0,n,.35,3.4,.0,8.56,'Dark')
    r.bar(c,0,n,-.24,.52,.0,.54,'Flank')
    r.bar(c,0,n,-.2,.72,3.95,4.58,'Flank')
    r.bar(c,0,n,-.09,.73,7.76,8.52,'Shade')
    c.part('Waiting')
    r.infill(c,.57,n-.44,.35,.71,2.94,blue[2:]+blue[:2],3.9,.18)
    r.infill(c,.57,n-.41,.35,4.98,2.65,warm[3:],4.72,.18)
    c.part('Outrigger')
    r.terrace(c,0,n,-1.36,3.23,8.95,1.09)
    r.terrace(c,1.3,n,-.95,.57,4.59,.58,'Shade','Shell')
    for s in [.84,9.42,17.67,26.11,34.65,44.31,54.23,63.76,72.44,81.33,89.92,n-.69]:
        r.rib(c,s,1.05,-.56,.04,-1.02,8.36,1.32)
    r.fence(c,34.91,n-.45,-1.03,8.95,1.06,4.3)
    c.part('Platform')
    # 上层候车廊向内让出观景步道，贴住近街台顶。右侧不再出现孤立的竖直端面。
    r.bar(c,.74,n,3.83,6.61,8.9,13.31,'Shade')
    r.infill(c,1.21,n-.27,3.83,9.56,2.79,blue,5.24,.17)
    r.terrace(c,.57,n,2.22,6.72,13.48,.85,'Roof','Shell')
    for u in [2.,11.,20.,29.,38.,47.,56.,65.,74.,83.,n-1.4]:
        r.rib(c,u,.91,2.96,8.92,2.47,13.48,1.22,'Shell')
    for lo,hi in [(35.74,39.28),(41.2,46.7),(49.31,56.23),(62.23,70.71),(75.,80.34),(82.86,n-.47)]:
        if hi>lo:r.hedge(c,lo,hi,-.7,8.95,1.14,1.64)
    return c

def planter(c,r,s,d,z,scale,side):
    # 只给公共平台标定花池、主干和树冠体量，保留步行带。落地阶段再换成既有的绿植件。
    p=lambda a,b,h:r.pos(s+a*scale,d+b*scale,z+h*scale)
    r.bar(c,s-1.77*scale,s+1.77*scale,d-1.02*scale,d+1.02*scale,z,z+.46*scale,'Flank')
    r.bar(c,s-1.63*scale,s+1.63*scale,d-.91*scale,d+.91*scale,z+.45*scale,z+.57*scale,'Pine')
    c.rod(paint('Dark'),p(0.,0.,.41),p(.26*side,.04,2.39),.195*scale,5,.118*scale)
    c.rod(paint('Dark'),p(.15*side,0,1.54),p(-1.03*side,-.11,2.47),.106*scale,5,.069*scale)
    c.rod(paint('Dark'),p(.21*side,0,1.75),p(.95*side,.12,2.64),.114*scale,5,.09*scale)
    for a,b,z1,rad,lift in [(-1.2*side,-.13,2.27,1.17,1.14),(.81*side,.14,2.45,1.66,1.57),(.13,-.44,3.07,1.13,1.12)]:
        pts=[];faces=[];tints=[]
        for j,(w,h) in enumerate([(.74,0.),(1.,.46),(.64,.89)]):
            for i in range(6):
                ang=i*math.pi/3.+side*.27
                pts.append(p(a+math.cos(ang)*rad*w+.19*h*side,b+math.sin(ang)*rad*.81*w,z1+h*lift))
        for row in [0,6]:
            for i in range(6):
                nxt=(i+1)%6
                faces.append((row+i,row+nxt,row+nxt+6,row+i+6))
                tints.append('Pine' if row==0 or i in (1,2) else 'Leaf')
        faces.extend([tuple(range(5,-1,-1)),tuple(range(12,18))]);tints.extend(['Pine','Leaf'])
        c.mesh(pts,faces,[paint(t) for t in tints])

def gardens():
    c=group('Court')
    c.part('WestPlanting')
    r=Run(outer)
    for t,d,h,side in [(11.3,1.66,.88,-1),(21.3,2.56,1.11,1),(25.13,3.12,.79,-1),(38.21,2.11,1.08,-1),(51.47,2.21,.92,1),(76.11,2.36,.83,-1),(84.31,3.12,1.,1)]:
        planter(c,r,t,d,8.782,h,side)
    c.part('CoolCourt')
    g=Run(inner)
    for t,h,side in [(13.4,.71,1),(47.56,.88,-1),(53.86,.76,1),(70.54,.968,1),(81.76,.84,-1)]:
        planter(c,g,t,1.95,8.94,h,side)
    return c
