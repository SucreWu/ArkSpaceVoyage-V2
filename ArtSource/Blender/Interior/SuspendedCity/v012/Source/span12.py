"""沿折线放样完整建筑截面。行进左侧是进深方向，外侧为临街面。"""
import math
from math import hypot
from mathutils import Vector
from terrace_kit import Cell,palette

# 体块阶段只传不透明色、基本明暗与粗糙度。窗格以统一色阶表示，不布置室内或新增光源。
clay={
 'Lime':(.69,.625,.495,.125,.61,.08),
 'Shell':(.52,.49,.408,.102,.62,.10),
 'Flank':(.344,.355,.322,.11,.66,.13),
 'Shade':(.115,.16,.16,.085,.69,.12),
 'Dark':(.037,.061,.072,.10,.67,.12),
 'Deep':(.018,.038,.052,.08,.7,.11),
 'Tin':(.086,.133,.14,.13,.52,.21),
 'Bay':(.13,.226,.256,.25,.53,.13),
 'Amber':(.828,.485,.218,.584,.62,.06),
 'Tea':(.535,.354,.182,.433,.64,.06),
 'Linen':(.844,.653,.416,.67,.64,.06),
 'Gilt':(.675,.343,.124,.222,.55,.15),
 'Roof':(.353,.366,.322,.13,.67,.08),
 'Pine':(.048,.165,.089,.117,.7,.02),
 'Leaf':(.179,.316,.107,.197,.69,.02),
 'Sky':(.136,.249,.253,.177,.62,.1),
 'Mist':(.296,.354,.348,.14,.62,.08)
}
palette.update({'V12'+k:v for k,v in clay.items()})
def paint(col):
    return 'V12'+col
def group(key):
    return Cell('Bend_'+key)

class Run:
    def __init__(self,points):
        self.pts=[Vector(p) for p in points]
        self.st=[0.]
        self.ns=[]
        for p,q in zip(self.pts,self.pts[1:]):
            d=q-p
            self.ns.append(Vector((-d.y,d.x)).normalized())
            self.st.append(self.st[-1]+d.length)
        self.length=self.st[-1]
        self.left=[self.ns[0]]
        for p,q in zip(self.ns,self.ns[1:]):
            assert p.dot(q)>.1
            self.left.append((p+q)/(1.+p.dot(q)))
        self.left.append(self.ns[-1])
    def pos(self,s,d,z):
        k=next((i for i,t in enumerate(self.st[1:]) if s<t),len(self.ns)-1)
        f=(s-self.st[k])/(self.st[k+1]-self.st[k])
        v=self.pts[k].lerp(self.pts[k+1],f)+self.left[k].lerp(self.left[k+1],f)*d
        return (v.x,v.y,z)
    def sweep(self,c,a,b,profile,m,ends=None):
        assert b>a+.001,(c.name,a,b)
        base=[a]+[t for t in self.st if a+.001<t<b-.001]+[b]
        n=len(profile)
        path=[self.pos(t,d,h) for t in base for d,h in profile]
        fs=[]; pal=[]
        if isinstance(m,str):m=[m]*n
        assert len(m)==n
        for j in range(len(base)-1):
            for i in range(n):
                k=(i+1)%n
                l=j*n
                fs.append((l+i,l+k,l+k+n,l+i+n))
                pal.append(m[i])
        fs.extend([tuple(reversed(range(n))),tuple(range(len(path)-n,len(path)))])
        pal.extend([ends or m[-1]]*2)
        c.mesh(path,fs,[paint(w) for w in pal])
    def bar(self,c,a,b,d,e,z,w,m,ends=None):
        assert e>d and w>z,(c.name,d,e,z,w)
        self.sweep(c,a,b,[(d,z),(e,z),(e,w),(d,w)],m,ends)
    def terrace(self,c,a,b,d,e,z,t=1.,top='Roof',edge='Lime',back='Flank'):
        # 楼板的下表面向梁收，鼻端与顶部倒角共用折线，各个转角保留连续厚度。
        self.sweep(c,a,b,[(d+t*.88,z-t),(e,z-t),(e,z),(d+t*.18,z),(d,z-.16*t),(d,z-.60*t)],
            ['Shade',back,top,edge,edge,'Flank'],back)
    def fin(self,c,s,w,profile,color,edge=None):
        self.sweep(c,s-w*.5,s+w*.5,profile,color,edge)
    def rib(self,c,s,w,d,z,e,h,thick=1.6,col='Shell'):
        # 倾斜大肋直接落在平台或基础，不以亮线模拟斜撑。
        self.fin(c,s,w,[(d+.26,z),(d+thick,z),(e+thick,h),(e+.2,h),(e,h-.28),(d,z+.32)],
            ['Shade','Flank',col,col,col,'Flank'], 'Flank')
    def beam(self,c,s,d,z,q,e,h,r,u=None,col='Shell'):
        ref=self.pos(s+.1,d,z)
        p=self.pos(s,d,z)
        c.strut(paint(col),p,self.pos(q,e,h),r,u or r,reference=tuple(y-x for x,y in zip(p,ref)))
    def fence(self,c,a,b,d,z,h=1.05,step=4.6,base=True):
        if base:self.bar(c,a,b,d,d+.25,z,z+.22,'Flank')
        self.bar(c,a,b,d+.035,d+.195,z+h-.128,z+h,'Tin')
        self.bar(c,a,b,d+.082,d+.16,z+h*.5,z+h*.5+.069,'Tin')
        n=max(1,round((b-a)/step))
        for i in range(n+1):
            u=a+.1+(b-a-.2)*i/n
            self.bar(c,u-.061,u+.061,d+.045,d+.17,z+.08,z+h-.093,'Tin')
    def hedge(self,c,a,b,d,z,h=1.14,w=1.45):
        self.sweep(c,a,b,[(d+.2,z),(d+w-.16,z),(d+w,z+.56),(d,z+.56)],['Flank','Shade','Dark','Shell'],'Flank')
        # 分枝叶冠只标绿色体量，控制两端低、中间高的自然轮廓。
        n=max(1,round((b-a)/2.9))
        for j in range(n):
            start=a+(b-a)*j/n
            u=(b-a)/n
            rise=h*(.9,.69,1.08,.78,1.17)[j%5]
            f=d+(.036,.11,-.165)[j%3]
            k=z+.48
            poly=[(f+.17,k),(d+w-.15,k),(d+w+.02,k+rise*.53),(d+w*.78,k+rise*.94),(d+w*.35,k+rise),(f-.11,k+rise*.53)]
            self.sweep(c,start-.08,start+u+.08,poly,['Pine','Pine','Leaf','Leaf','Leaf','Pine'],'Pine')
    def infill(self,c,a,b,d,z,h,pattern,span=4.5,bar=.18,base='Deep'):
        # 虚实节奏按户组划分，正面以深框、暖内层及冷色空隔表示。全部为实体色块。
        count=max(1,round((b-a)/span))
        width=(b-a)/count
        for j in range(count):
            lo=a+j*width;hi=lo+width
            tint=pattern[j%len(pattern)]
            if tint!='-':
                self.bar(c,lo+bar,hi-bar,d-.08,d+.04,z,z+h,tint)
                if width>3.:
                    t=lo+(.38,.62,.5)[j%3]*width
                    self.bar(c,t-.049,t+.049,d-.18,d-.075,z-.045,z+h+.045,base)
            self.bar(c,lo+.01,lo+bar*.97,d-.28,d+.15,z-.24,z+h+.29,'Tin')
