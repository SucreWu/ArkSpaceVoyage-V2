"""在较大平面上增加少量内点，用于离线光照插值。外轮廓和原有 UV 保持不变。"""
from parts import *


def inset(g):
    src=g.f
    params=g.props
    g.f=[]
    g.props=[]
    for f,(mat,uv,smooth) in zip(src,params):
        if smooth or uv or mat in LAMPS or len(f)<4 or mat=="floor":
            g.face(f,mat,uv,smooth)
            continue
        v=[g.v[i] for i in f]
        lo=[min(p[k] for p in v) for k in range(3)]
        hi=[max(p[k] for p in v) for k in range(3)]
        spans=[b-a for a,b in zip(lo,hi)]
        small=spans.index(min(spans))
        a,b=((1,2),(0,2),(0,1))[small]
        if spans[small]>.00015 or min(spans[a],spans[b])<.224 or spans[a]*spans[b]<.18:
            g.face(f,mat,uv,smooth)
            continue
        mid=sum(v,Vector())/len(v)
        # 内缩一圈外沿，在灯板和墙根之间留出可插值的过渡区。
        border=[]
        for pa,pb in zip(v,v[1:]+v[:1]):
            count=max(1,round((pb-pa).length/.43))
            border.extend(pa.lerp(pb,i/count) for i in range(count))
        inside=[]
        for p in border:
            q=p.copy()
            for k in (a,b):
                q[k]=mid[k]+(p[k]-mid[k])*max(.41,1-.21/spans[k])
            inside.append(q)
        outer=g.add(border)
        inner=g.add(inside)
        center=g.add([mid])[0]
        tile=FINISH.index(mat)
        def piece(ids):
            coords=[((tile%8+.122+.75*(g.v[i][a]-lo[a])/spans[a])/8,
                   1-(tile//8+.101+.8*(hi[b]-g.v[i][b])/spans[b])/4) for i in ids]
            g.face(ids,mat,coords)
        for i in range(len(inner)):
            j=(i+1)%len(inner)
            piece([outer[i],outer[j],inner[j],inner[i]])
            piece([inner[i],inner[j],center])
