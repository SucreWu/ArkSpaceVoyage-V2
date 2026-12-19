"""以检修甲的原始网格验证装配间隙和紧固件，同时生成控制台使用的正交投影数据。"""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0,os.environ["ROOM_KIT"])
from mathutils.bvhtree import BVHTree
from parts import Geo, Vector, ART
import tide
import mecha


def assembly(g):
    # 先合并共享顶点，再合并实际相交的分件。约三分之一毫米为接触容差。
    parent=list(range(len(g.v)))
    def find(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    def connect(i,j):
        a,b=find(i),find(j)
        parent[max(a,b)]=min(a,b)
    for face in g.f:
        for i in face[1:]:
            connect(face[0],i)
    pieces=len({find(i) for i in range(len(g.v))})
    tree=BVHTree.FromPolygons(g.v,g.f,epsilon=.00032)
    for a,b in tree.overlap(tree):
        connect(g.f[a][0],g.f[b][0])
    groups=len({find(i) for i in range(len(g.v))})
    assert groups==1,("存在悬空件",groups)
    assert abs(max(p.z for p in g.v)-2.093)<.0001 and abs(min(p.z for p in g.v))<.0001
    # 用归一化椭圆度估计透过整段扫描行程的保守净距，另扣掉压边及弧线离散误差。
    x,y=mecha.SCAN_X,mecha.SCAN_Y
    rho=max((((p.x-mecha.SCAN_OFFSET)/x)**2+(p.y/y)**2)**.5 for p in g.v)
    clearance=(1-rho)*min(x,y)-.011
    assert clearance>.018,("扫描带与外壳相交",clearance)
    scanner=Geo("Halo")
    mecha.halo(scanner)
    rig=BVHTree.FromPolygons(g.v,g.f)
    lab=Geo("Suit")
    mecha.cradle(lab)
    bench=BVHTree.FromPolygons([p-Vector(mecha.AXLE) for p in lab.v],lab.f)
    for tick in range(81):
        z=1.256-mecha.AXLE[2]+.79*(tick/40-1)
        moving=BVHTree.FromPolygons([p+Vector((0,0,z)) for p in scanner.v],scanner.f)
        assert not moving.overlap(rig),("扫描设备穿过机体",tick)
        assert not moving.overlap(bench),("扫描设备穿过固定夹具",tick)
    # 先把扫描头升至盔顶上方，再纵向送出转台，最后复核整周旋转。
    from mathutils import Matrix
    from math import radians
    base=Geo("Turntable")
    mecha.turntable(base)
    feet=BVHTree.FromPolygons(base.v,base.f)
    fixture=[p-Vector(mecha.AXLE) for p in lab.v]+[p+Vector((0,0,2.344-mecha.AXLE[2])) for p in scanner.v]
    faces=lab.f+[tuple(len(lab.v)+i for i in f) for f in scanner.f]
    states=[(.984*i/16,0) for i in range(17)]+[(.984,a) for a in range(5,360,5)]
    for advance,angle in states:
        transform=Matrix.Rotation(radians(-angle),4,"Z")@Matrix.Translation((advance,0,0))
        static=BVHTree.FromPolygons([transform@p for p in fixture],faces)
        for part,key in ((rig,"机体"),(feet,"托台")):
            touches=static.overlap(part)
            if touches:
                first=faces[touches[0][0]]
                raise ValueError(("检修架发生干涉",key,advance,angle,len(touches),[tuple(fixture[k]) for k in first]))
    checks={"托台位置数":len(states),"高米":2.093,"分件":pieces,"接合组":groups,"弧带保守净距毫米":round(1000*clearance,2),
            "扫描位置数":81,"三角形":sum(len(f)-2 for f in g.f)}
    print("检修甲通过结构复核",checks,flush=True)
    return checks


def panels(g):
    # 按首个交点区分外缘、折线、烤漆、金属和指示灯。屏幕轮廓随模型变化。
    tree=BVHTree.FromPolygons(g.v,g.f)
    views=[]
    for eye,axis in [((-1,0,0),(0,1,0)),((0,1,0),(1,0,0)),((1,0,0),(0,-1,0))]:
        d=Vector(eye)
        across=Vector(axis)
        rays=[]
        for i in range(198):
            line=[]
            for j in range(114):
                p=d+across*((j-56.5)*.0109)+Vector((0,0,1.0465+(98.5-i)*.0109))
                pos,n,idx,dist=tree.ray_cast(p,-d,2)
                line.append(None if idx is None else (dist,n,g.props[idx][0]))
            rays.append(line)
        def color(x,y):
            pt=rays[y][x]
            if pt is None:
                return " "
            z,n,k=pt
            if k=="ice":
                return "5"
            adjacent=[rays[y+j][x+i] for i,j in ((1,0),(-1,0),(0,1),(0,-1))]
            if None in adjacent:
                return "4"
            if any(abs(z-a)>.04 or n.dot(b)<.48 for a,b,c in adjacent[:3]):
                return "3"
            return "2" if k in ("shield","steel","titan") else "1"
        views.append(["".join(color(x,y) for x in range(114)) for y in range(198)])
    return views


def check():
    g=Geo("Rig")
    tide.rig(g)
    result=assembly(g)
    (ART/"检修甲结构.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf8")
    (ART/"检修台投影.json").write_text(json.dumps(panels(g),indent=1),encoding="utf8")


if __name__=="__main__":
    check()
