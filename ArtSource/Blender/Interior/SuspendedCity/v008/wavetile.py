"""以主脊 s=0 真实接缝切出相邻两块水。所有级别共用同一条截面、法切线和四通道权重。"""
import bpy
from elements import *
sys.path.insert(0,str(SRC.parent/'v007'))
from water import ROWS,COLS,WIDTH,weights
def continuous():
    # 以第 52 帧求值结果为准。中点沿实际面片边线细分，避免新增截面极值。
    s=bpy.context.scene
    assert s.frame_current==52
    me=bpy.data.objects['Ocean_W2'].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    n=len(ROWS)*WIDTH
    a=np.empty(len(me.vertices)*3,np.float32)
    me.vertices.foreach_get('co',a)
    p=a.reshape(-1,3)[:n].reshape(len(ROWS),WIDTH,3).astype(np.float64)
    u0,u1=COLS.index(-33),COLS.index(25)
    i0,i1=ROWS.index(-26),ROWS.index(26)
    a=p[i0:i1+1,u0:u1+1]
    h=2*a.shape[0]-1
    w=a.shape[1]
    full=np.empty((h,w,3),np.float64)
    full[::2]=a
    full[1::2]=.5*(a[1:]+a[:-1])
    along=np.linspace(-26,26,h)
    cross=np.array(COLS[u0:u1+1],float)
    # 以原面弧长平铺，避免 U 回折时纹理倒向或压扁。
    center=h//2
    length=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(full[center],axis=0),axis=1))])
    ds=np.gradient(full,axis=0)
    du=np.gradient(full,axis=1)
    tangent=norm(du)
    normal=norm(np.cross(du,ds))
    assert float(normal[center,1,2])<-.6
    uv=np.stack(np.meshgrid(length/8,along/8),axis=2)
    uvb=np.stack(np.meshgrid(.01+length*.98/length[-1],.5+along/54),axis=2)
    rgba=np.array([[weights(s,u)for u in cross]for s in along],np.float32)
    return full,dict(tangent=tangent,normal=normal,uv=uv,uvb=uvb,rgba=rgba)
def chunks(lod):
    full,attrs=continuous()
    h,w=full.shape[:2]
    z=h//2
    out=[]
    for name,l,r in [('Near',0,z),('Far',z,h-1)]:
        b=Bundle('Wave_'+name,'Wave',(-24,80,44.4),'共享主脊基准，s=0 从浪腹切到薄沿。双面开放水片，底面朝人。','不参与步行',{'type':'tide','fps':24,'rest':52,'periods':[9.7,5.1],'range':[1,288],'sRange':[.25*(l-z),.25*(r-z)]})
        rows=np.arange(l,r+1,2**lod)
        if rows[-1]!=r:rows=np.append(rows,r)
        points=full[rows].reshape(-1,3)
        fields={k:v[rows].reshape(-1,v.shape[-1]).astype(np.float32)for k,v in attrs.items()}
        idx=np.arange(len(rows)*w).reshape(-1,w)[:-1,:-1].flatten()
        tri=np.stack((idx,idx+1,idx+1+w,idx,idx+1+w,idx+w),axis=1).reshape(-1,3)
        b.add('Tide_'+name,points,tri,'Tide',**fields)
        out.append(b)
    return out