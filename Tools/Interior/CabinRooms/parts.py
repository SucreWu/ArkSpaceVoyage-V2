"""以米为单位绘制设备。X 朝前，Y 朝右，Z 朝上，写出时统一转为 Blender 厘米坐标。"""
import json
import os
from contextlib import contextmanager
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

from mathutils import Euler, Matrix, Vector

ART = Path(os.environ["ROOM_ART"])
KIT = Path(os.environ["ROOM_KIT"])
WORK = Path(os.environ["ROOM_WORK"])
MESH = ART / "Mesh"
MESH.mkdir(exist_ok=True)
FINISH = json.loads((ART/"色板.json").read_text(encoding="utf8"))
LAMPS = {"ice":1.75,"sun":1.85,"ivory":1.6,"mint":1.65,"blue":1.8,"violet":1.3,"rose":1.55,"white":1.75}
AXES = [
    ((0,1,0),(0,0,1),(1,0,0)),
    ((-1,0,0),(0,0,1),(0,1,0)),
    ((0,1,0),(-1,0,0),(0,0,1))
]
TAU = pi*2


def outline(w,h,c=.0,steps=1):
    a,b = w*.5,h*.5
    if c<=.0001:
        return [(-a,-b),(a,-b),(a,b),(-a,b)]
    c = min(c,a*.995,b*.995)
    return [(x+c*cos(radians(deg+90*i/steps)), y+c*sin(radians(deg+90*i/steps)))
            for x,y,deg in [(a-c,b-c,0),(c-a,b-c,90),(c-a,c-b,180),(a-c,c-b,270)]
            for i in range(steps+1)]


def plane(p,axis):
    x,y,z = [Vector(v) for v in AXES[axis]]
    cen = Vector(p)
    return lambda u,v,d=0: cen+x*u+y*v+z*d


def ellipse(n=16,ang=0):
    return [(cos(TAU*i/n+radians(ang)),sin(TAU*i/n+radians(ang))) for i in range(n)]


class Geo:
    def __init__(self,name):
        self.name = name
        self.v = []
        self.f = []
        self.props = []
        self.m = Matrix.Identity(4)

    @contextmanager
    def at(self,p=(0,0,0),rot=(0,0,0),scale=(1,1,1)):
        # 局部操作台、关节、斜撑均沿同一组轴组合。
        prev = self.m
        self.m = prev @ Matrix.Translation(p) @ Euler(tuple(map(radians,rot)),"XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((*scale,1))
        try:
            yield self
        finally:
            self.m = prev

    def add(self,pts):
        ids = list(range(len(self.v),len(self.v)+len(pts)))
        self.v.extend(self.m @ Vector(p) for p in pts)
        return ids

    def face(self,ids,mat,uv=None,smooth=False):
        if self.m.to_3x3().determinant()<0:
            ids = ids[::-1]
            if uv:
                uv = uv[::-1]
        self.f.append(tuple(ids))
        self.props.append((mat,uv,smooth))

    def join(self,a,b,mat,smooth=False,flip=False,closed=True):
        for i in range(len(a) if closed else len(a)-1):
            j = (i+1)%len(a)
            q = [a[i],a[j],b[j],b[i]]
            self.face(q[::-1] if flip else q,mat,None,smooth)

    def lathe(self,rows,mat,smooth=False,cap=True):
        prev = None
        for j,row in enumerate(rows):
            ids = self.add(row)
            if prev is None:
                if cap:
                    self.face(ids[::-1],mat if isinstance(mat,str) else mat[0])
            else:
                self.join(prev,ids,mat if isinstance(mat,str) else mat[j-1],smooth)
            prev = ids
        if cap:
            self.face(prev,mat if isinstance(mat,str) else mat[-1])

    def hull(self,p,xy,d,mat,axis=0):
        pt = plane(p,axis)
        self.lathe([[pt(u,v,t) for u,v in xy] for t in [-d*.5,d*.5]],mat)

    def cut(self,p,w,h,d,mat,c=.0,axis=0,b=.0,k=1):
        pt = plane(p,axis)
        b = min(b,.46*d,.23*w,.23*h)
        levels = [(-d*.5,b),(-d*.5+b,0),(d*.5-b,0),(d*.5,b)] if b>.0005 else [(-d*.5,0),(d*.5,0)]
        self.lathe([[pt(u,v,t) for u,v in outline(w-pad*2,h-pad*2,max(c-pad*.5,c*.4),k)]
                    for t,pad in levels],mat)

    def box(self,p,size,mat,c=.0,b=.0,axis=2,k=1):
        x,y,z = size
        w,h,d = [(y,z,x),(x,z,y),(y,x,z)][axis]
        self.cut(p,w,h,d,mat,c,axis,b,k)

    def frame(self,p,w,h,d,t,mat,c=.08,axis=0,b=.0,k=1):
        pt = plane(p,axis)
        b = min(b,d*.45,t*.44)
        if not (min(w,h)>2*t and t>0):
            raise ValueError((w,h,d,t,mat))
        # 多层压边共用连续剖面，可直接穿过内孔。
        profile = [(0,-d*.5),(0,d*.5),(t,d*.5),(t,-d*.5)]
        if b>.0005:
            profile = [(0,-d*.5+b),(0,d*.5-b),(b,d*.5),(t-b,d*.5),
                       (t,d*.5-b),(t,-d*.5+b),(t-b,-d*.5),(b,-d*.5)]
        rows = [self.add([pt(u,v,z) for u,v in outline(w-off*2,h-off*2,max(.003,c-.55*off),k)])
                for off,z in profile]
        for i,row in enumerate(rows):
            self.join(row,rows[(i+1)%len(rows)],mat)

    def rod(self,start,end,r,mat,n=10,r2=None,b=0,smooth=True,ang=0):
        a,z = Vector(start),Vector(end)
        length = (z-a).length
        if length<.0005:
            raise ValueError((start,end))
        f = (z-a).normalized()
        u = f.cross(Vector((1,0,0)) if abs(f.x)<.8 else Vector((0,1,0))).normalized()
        v = f.cross(u)
        r2 = r if r2 is None else r2
        b = min(b,length*.45,r*.4,r2*.4)
        levels = [(a+f*b,r),(z-f*b,r2)]
        if b>.0005:
            levels = [(a,r-b)]+levels+[(z,r2-b)]
        self.lathe([[p+(x*u+y*v)*s for x,y in ellipse(n,ang)] for p,s in levels],mat,smooth)

    def cyl(self,p,r,d,mat,axis=2,n=16,b=0,smooth=True,ang=0):
        v = Vector(AXES[axis][2])*d*.5
        self.rod(Vector(p)-v,Vector(p)+v,r,mat,n,b=b,smooth=smooth,ang=ang)

    def line(self,pts,r,mat,n=6):
        for a,b in zip(pts,pts[1:]):
            self.rod(a,b,r,mat,n)

    def arc(self,p,r,width,d,mat,axis=2,n=32,start=0,end=360):
        pt = plane(p,axis)
        cross = [(r-width*.5,-d*.5),(r+width*.5,-d*.5),(r+width*.5,d*.5),(r-width*.5,d*.5)]
        prev = None
        closed = abs(end-start-360)<.001
        for i in range(n if closed else n+1):
            a = radians(start+(end-start)*i/n)
            row = self.add([pt(s*cos(a),s*sin(a),z) for s,z in cross])
            if prev is None:
                first = row
                if not closed:
                    self.face(row,mat)
            else:
                self.join(prev,row,mat,flip=True)
            prev = row
        if closed:
            self.join(prev,first,mat,flip=True)
        else:
            self.face(prev[::-1],mat)

    def body(self,levels,mat,n=12,smooth=True,expo=1,ang=0):
        def s(t):
            return (1 if t>=0 else -1)*abs(t)**expo
        self.lathe([[(x+rx*s(u),y+ry*s(v),z) for u,v in ellipse(n,ang)]
                    for z,x,y,rx,ry in levels],mat,smooth)

    def ball(self,p,size,mat,n=12,k=6):
        x,y,z = p
        a,b,c = size
        angles = [-1.48+2.96*i/k for i in range(k+1)]
        self.body([(z+c*sin(t),x,y,a*cos(t),b*cos(t)) for t in angles],mat,n,True)

    def taper(self,p,w,h,w2,h2,d,c,mat):
        x,y,z=p
        self.lathe([[(x-v,y+u,z+shift) for u,v in outline(a,b,c)]
                    for a,b,shift in [(w,h,-d*.5),(w2,h2,d*.5)]],mat)

    def screen(self,p,w,h,signal,axis=0,normal=-1):
        # 信号屏按观察方向落 UV。顶部取图集上边，台面从负 X 方向阅读。
        if signal<0:
            x,y,a,b = 0,0,1,1
        else:
            section = int(signal)
            a = .50
            b = .125 if section>5 else .25
            x = (section%2)*a
            y = (section//2)*.25+(.125 if signal>section else 0)
        pt = plane(p,axis)
        coords = [(0,1),(1,1),(1,0),(0,0)]
        if axis==2:
            ids=self.add([pt((u-.5)*w,(v-.5)*h) for u,v in coords])
            if normal==1:
                ids.reverse()
                coords.reverse()
        else:
            # 屏幕从负法线观察时，左下至右上需反转绕序。
            ids=self.add([pt((.5-u)*w*normal,(.5-v)*h) for u,v in coords])
            ids.reverse()
            coords.reverse()
        self.face(ids,"display" if signal>=0 else "sky",[(x+(.004+.992*u)*a,1-y-(.004+.992*v)*b) for u,v in coords])

    def slot(self,p,w,h,mat,axis=0):
        self.cut(p,w,h,.009,mat,min(w,h)*.24,axis)

    def grill(self,p,w,h,axis=0,n=5,side=-1):
        off = Vector(AXES[axis][2])*side
        self.cut(p,w,h,.012,"rubber",.025,axis)
        for i in range(n):
            v = Vector(p)+off*.009+Vector(AXES[axis][1])*h*((i+.5)/n-.5)*.84
            self.cut(v,w*.92,h*.36/n,.009,"titan",.004,axis)
