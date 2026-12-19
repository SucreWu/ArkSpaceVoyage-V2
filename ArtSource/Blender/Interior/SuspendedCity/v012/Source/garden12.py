"""复用近街花槽材质和月桂叶色。以实体折叶和枝序代替占位块，远处不使用遮罩卡片。"""
from math import sin,cos,pi
from mathutils import Vector
from house12 import band,sequence
from span12 import Run
from living import shoot
import street12
pots=[]
trees=[]

def frond(c,base,direct,length,lift,width,tip,colour,fold=True):
    # 叶片从叶柄起，沿中脉掠向光侧。左右半叶共享脊线，真实背面供从桥下回看。
    aim=Vector((cos(direct),sin(direct),0.))
    side=Vector((-aim.y,aim.x,0.))*width
    mid=base+aim*(length*.48)+Vector((0,0,lift))
    left=mid-side;right=mid+side
    end=base+aim*length+Vector((0,0,tip))
    if fold:
        vein=mid+Vector((0.,0.,width*.49))
        pts=[base,left,end,right,vein]
        fs=[(j,(j+1)%4,4) for j in range(4)]
    else:
        pts=[base,left,end,right]
        fs=[(0,1,3),(1,2,3)]
    c.mesh(pts,fs+[(0,2,1),(0,3,2)],colour)

def sprig(c,base,span,h,k,light=1.):
    # 遵循近街 shoot 的黄金角叶序。越远越少用折脊，保持亮暗错落的边缘。
    p=Vector(base)
    for j in range(6):
        q=sequence(k*2+j)
        turn=k*.923+j*2.39996+.43*q
        length=span*(.95-.076*j)*(.9+.22*sequence(k+j))
        climb=h*(.31+.115*j)
        t=('Laurel','Fern','Leaf','Laurel','Moss','Tender')[j]
        if light<.43 and j>=3:t=('Fern','Leaf','Leaf')[j-3]
        frond(c,p,turn,length,climb*(.85+.18*q),length*(.218+.152*q),climb*(.69+.08*j),t,False)
        if j==3 and h>.67:
            spur=p+Vector((cos(turn)*length*.43,sin(turn)*length*.43,climb*.88))
            frond(c,spur,turn-.73,length*.71,climb*.58,length*.167,climb*.43,'Leaf',False)

def hedge(r,c,a,b,d,z,h=1.14,w=1.45):
    old=c.name
    # 花槽与原护栏同轴，沿桥坡抬高的操作仍由原步桥统一执行。
    r.sweep(c,a,b,[(d+.2,z),(d+w-.16,z),(d+w,z+.56),(d,z+.56)],['Graphite','Basalt','Soil','Petrol'],'Basalt')
    band(r,c,a+.01,b-.01,d-.008,z+.455,.095,'Copper' if int(a)%3 else 'Titanium')
    n=max(2,round((b-a)/(1.28 if z<13.9 else 1.65)))
    pots.append(dict(wing=c.key,part=old,run=b-a,count=n,height=h))
    for j in range(n):
        s=a+(b-a)*(j+.5)/n
        grow=sequence(a*6+j+z)
        u=d+w*(.43+.12*sin(j*2.4))
        p=r.pos(s,u,z+.541)
        scale=h*(.77+.41*grow)
        sprig(c,p,min(w*.78,(b-a)/n*1.05),scale,j+a*2+z,grow)
        if c.key=='Bend_Gallery' and j%2==0:
            shoot(c,*r.pos(s+.17,u-.19,z+.54),scale*.8,j*.84,.1,1)
        if j%3==1 and z<12.:
            frond(c,Vector(r.pos(s,u,z+.554)),(j+a)*1.41,w*.75,scale*.54,.173,scale*.085,'Leaf')

def canopy(c,p,scale,side,key):
    # 拉开冠层间的透光缝，枝端各承托一丛不同朝向的叶片。强光边保留嫩叶。
    for j in range(7):
        a=side*(j*2.39996+.29*key)
        colour=('Laurel','Fern','Leaf','Leaf','Laurel','Moss','Tender')[(j+int(key))%7]
        reach=scale*(1.13+.24*sequence(key*13+j)-.044*j)
        lift=scale*(.27+.096*j)
        length=reach*(.72+.25*sequence(key+j*3.17))
        size=length*(.215+.14*sequence(j+key))
        frond(c,p,a,length,lift,size,lift*(.69+.094*j),colour,j in (1,4,6))
        # 侧生嫩叶偏离主枝方向，打散放射形轮廓。
        if j in (0,2,4,5):
            side_leaf=p+Vector((cos(a)*length*.41,sin(a)*length*.41,lift*.855))
            frond(c,side_leaf,a+.69*side,length*.785,lift*.62,size*.71,lift*.59,'Leaf' if j!=4 else 'Tender',False)

def planter(c,r,s,d,z,scale,side):
    def p(a,b,h):return Vector(r.pos(s+a*scale,d+b*scale,z+h*scale))
    r.bar(c,s-1.77*scale,s+1.77*scale,d-1.02*scale,d+1.02*scale,z,z+.46*scale,'Petrol')
    r.bar(c,s-1.63*scale,s+1.63*scale,d-.91*scale,d+.91*scale,z+.45*scale,z+.57*scale,'Soil')
    band(r,c,s-1.754*scale,s+1.754*scale,d-1.027*scale,z+.37*scale,.086*scale,'Handrail')
    # 支杈从主干的实接点分叉，保持原有每棵树的株心、冠幅、长势方向。
    foot=p(0.,0.,.48)
    fork=p(.18*side,.027,1.76)
    neck=p(.34*side,.065,2.43)
    peak=p(.13*side,-.25,3.07)
    c.rod('Wood',foot,fork,.154*scale,5,.101*scale,False)
    c.rod('Wood',fork,neck,.104*scale,4,.076*scale,False)
    c.rod('Wood',neck,peak,.081*scale,4,.046*scale,False)
    ends=[(fork,p(-1.16*side,-.17,2.31),1.),(fork,p(.96*side,.21,2.51),1.24),
          (neck,p(-.41*side,.68,2.81),.84),(neck,p(.87*side,-.69,2.62),.91)]
    for j,(a,b,size) in enumerate(ends):
        mid=a.lerp(b,.54)+Vector((0,0,-.087*scale))
        c.rod('Wood',a,mid,.091*scale,4,.064*scale,False)
        c.rod('Wood',mid,b,.065*scale,3,.023*scale,False)
        canopy(c,b,scale*size,side,s+.82*j)
    canopy(c,peak,scale*1.04,side,s+7)
    for t in [-1.15,.94]:sprig(c,p(t,.0,.558),scale*.81,scale*.58,t*3+s)
    trees.append(dict(group=c.key,foot=list(foot),scale=scale))

def attach():
    Run.hedge=hedge
    street12.planter=planter
