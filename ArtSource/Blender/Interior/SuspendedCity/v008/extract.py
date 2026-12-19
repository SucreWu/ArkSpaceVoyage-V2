"""在后台从标定母版抽取指定的装配族，保持实例与活动部件分离。"""
import sys,bpy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
import geometry
run,*groups=sys.argv[sys.argv.index('--')+1:]
out=SRC/run
out.mkdir(exist_ok=False)
scene=geometry.scene()
from mathutils.bvhtree import BVHTree
from mathutils import Vector as V
def occlusion(b):
    # 以 5 个半球方向，从各刚性件的代表性面测试 24 厘米内相邻遮蔽。
    # 只给静态不透明构件烘焙局部的保守暗化。移动件不写死外围阴影。
    if b.path or b.group in ('Wave','Tree') or len(b.components)<2:return
    pts=[];faces=[]
    for d,o in b.components:
        if d['slot']!='Body':continue
        base=len(pts)
        faces.extend((o['f']+base).tolist());pts.extend(o['v'].tolist())
    tree=BVHTree.FromPolygons(pts,faces,all_triangles=True)
    for d,a in b.components:
        if d['slot']!='Body':continue
        v=a['v'];f=a['f']
        p=v[f]
        cross=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        size=np.linalg.norm(cross,axis=1)
        weights=[]
        for i in np.argsort(-size)[:6]:
            if size[i]<1.e-10:continue
            n=V(cross[i]).normalized();u=n.orthogonal().normalized();z=n.cross(u)
            pt=V(p[i].mean(0))+n*.0006
            for axis in (n,n+u,n-u,n+z,n-z):
                hit,_,_,dist=tree.ray_cast(pt,axis.normalized(),.24)
                weights.append(0 if hit is None else max(0,1-dist/.24))
        d['occlusion']=round(1.-.463*sum(weights)/max(1,len(weights)),4)
all_assets=[]
for name in groups:
    if name in ('home','kiosk','guard'):fn=getattr(geometry,name)
    elif name=='wave':
        from wavetile import chunks as fn
    elif name=='arbor':
        from foliage import arbor as fn
    for level in range(3):
        stats={}
        for b in fn(level):
            occlusion(b)
            tri=b.save(out,level)
            stats[b.key]=tri
            all_assets.append({'样件':b.key,'类别':b.group,'细节':level,'三角面':tri,'实例':len(b.instances),'部件数':len(b.components)})
        print('已提取',name,level,stats,flush=True)
rec(EV/(run+'.json'),all_assets)