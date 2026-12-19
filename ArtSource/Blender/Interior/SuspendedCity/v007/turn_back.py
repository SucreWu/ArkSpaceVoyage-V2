"""高台原位抬头时按相同世界方向重采样亮度。只计算对应误差，不重制影片或截图。"""
from film import *
from scipy.ndimage import map_coordinates
def score():
    trace=read(ev/'recall.json')['实测']
    film=read(ev/'LookBack.json')
    assert film['输入']['路径摘要']==digest(ev/'recall.json')
    shots=[json.loads(s)for s in (ev/'LookBack/timings.jsonl').read_text('utf8').splitlines()if s.strip()]
    def values(n):
        p=ev/'LookBack'/('%04d.png'%n)
        assert shots[n-1]['SHA256']==digest(p)
        with Image.open(p)as im:
            assert im.size==(1600,900)
            return np.array(im.convert('L'),np.float32)
    w,h=1600,900
    f=(w/2)/np.tan(np.radians(44.))
    y,x=np.mgrid[1:h:3,1:w:3]
    xx=(x+.5-w/2)/f
    yy=-(y+.5-h/2)/f
    out=[]
    older=values(251)
    for n in range(252,261):
        newer=values(n)
        A,B=[np.array(a['世界矩阵'])for a in trace[n-2:n]]
        assert np.allclose(A[:3,3],B[:3,3],rtol=0,atol=1e-6)
        angle=np.degrees(np.arccos(np.clip(np.dot(A[:3,2],B[:3,2]),-1,1)))
        R=np.linalg.solve(B[:3,:3],A[:3,:3])
        dx,dy,dz=[a*xx+b*yy-c for a,b,c in R]
        u=w/2-.5-f*dx/dz
        v=h/2-.5+f*dy/dz
        good=(dz<0)&(u>=0)&(u<=w-1)&(v>=0)&(v<=h-1)
        match=map_coordinates(newer,[v[good],u[good]],order=1)
        direct=newer[y[good],x[good]]
        ref=older[y[good],x[good]]
        full=float(np.abs(newer-older).mean(dtype=np.float64))
        assert abs(full-film['差值'][n-2][1])<1e-4
        stat=dict(帧=n,转角度=round(float(angle),5),光心移动米=0,共同视野样本=int(good.sum()),全幅灰度差=round(full,5),同屏均差=round(float(np.mean(abs(direct-ref))),5),同方向均差=round(float(np.mean(abs(match-ref))),5))
        if n in [255,256]:print(stat,flush=True)
        out.append(stat)
        older=newer
    report=dict(脚本=digest(Path(__file__)),影片=digest(ev/'LookBack.json'),实走=digest(ev/'recall.json'),口径='光心不动，画幅 1600 × 900，水平 88 度。每三行三列取第 2 个像素中心，用两帧相机世界矩阵把第一张图的视线投到后一张图，用双线性插值读取亮度。仅比较两帧都能看到的方向。数值为显示灰度 0 至 255 的平均绝对差。水、车、树叶和投光仍会变化。未改动原图原片。',逐帧=out)
    p=ev/'turn_back.json'
    if p.exists():assert read(p)==report
    else:
        with p.open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2)
if __name__=='__main__':score()
