"""沿实际机位复查转身段的变亮或移屏。不改动任何图像，不对视频做稳像。"""
from pathlib import Path
import json,hashlib,math
from math import radians,degrees,tan
from PIL import Image
import numpy as np
here=Path(__file__).resolve().parent
ev=here.parents[4]/'Saved/Cabin/SuspendedCity'/here.name
def load(name):return json.loads((ev/(name+'.json')).read_text('utf8'))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def actual(f):
    path=ev/'WalkIn'/('%04d.png'%f)
    a=np.asarray(Image.open(path).convert('L'),np.int16)
    assert a.shape==(720,1280)
    return a
def direction(w0,w1):
    a=w0[:3,2]
    b=w1[:3,2]
    return degrees(math.acos(float(np.clip(a@b/(np.linalg.norm(a)*np.linalg.norm(b)),-1,1))))
def screen(mat,xyz):
    q=(xyz-mat[:3,3])@mat[:3,:3]
    proj=-q[:,:2]/q[:,2:]*np.array([1.,-1.])*640/tan(radians(44))+np.array([639.5,359.5])
    pick=(q[:,2]<0)&(proj.min(1)>=0)&(proj[:,0]<1279)&(proj[:,1]<719)
    return proj,pick
def sample(pix,im):
    x,y=pix.T
    i=x.astype(int);j=y.astype(int)
    u=x-i;v=y-j
    return ((1-u)*im[j,i]+u*im[j,i+1])*(1-v)+v*((1-u)*im[j+1,i]+u*im[j+1,i+1])
def main():
    motion=load('arrival')['实测']
    stats=load('WalkIn')
    assert len(motion)==stats['逐帧摘要通过']==288
    assert digest(ev/'arrival.json')==stats['输入']['路径摘要']
    assert stats['差值最高的五帧'][0][0]==170
    # 用导槽轴所在平面取均匀控制点。柜员、外挑和背板不在平面上，不能把残差等同闪烁。
    u,v=np.meshgrid(np.linspace(13.85,18.15,303),np.linspace(.17,2.65,175))
    xyz=np.column_stack([np.full(u.size,-14.025),u.ravel(),v.ravel()])
    prior=actual(154)
    marks=[]
    for f in range(155,193):
        now=actual(f)
        a,b=motion[f-2:f]
        ma,mb=(np.asarray(r['世界矩阵'])for r in (a,b))
        uv0,ok0=screen(ma,xyz);uv1,ok1=screen(mb,xyz)
        keep=ok0&ok1
        assert keep.any()
        p=uv0[keep];q=uv1[keep]
        first=sample(p,prior)
        value=sample(q,now)
        stepped=sample(q,prior)
        d=abs(now-prior)
        assert abs(d.mean()-stats['差值'][f-2][1])<.00001
        travel=float(np.linalg.norm(mb[:3,3]-ma[:3,3]))
        y,pitch=b['方位及仰角']
        row=dict(帧=f,偏航度=round(y,4),俯仰度=round(pitch,4),光轴转动度=round(direction(ma,mb),5),光心移动米=round(travel,6),全幅均差=round(float(d.mean()),5),全幅亮度均值变化=round(float((now-prior).mean()),5),参考点数=len(p),参考面移屏中位像素=round(float(np.median(np.linalg.norm(p-q,axis=1))),3),同屏位置均差=round(float(abs(stepped-value).mean()),4),同平面位置均差=round(float(abs(first-value).mean()),4))
        marks.append(row)
        prior=now
    high=max(marks,key=lambda r:r['全幅均差'])
    summary=dict(输入=digest(ev/'WalkIn.json'),路线=digest(ev/'arrival.json'),范围='H 经过后第 155 至 192 帧，各与前一帧比。1280 × 720，显示灰度 8 位。',计量='在 X −14.025 的卷帘导槽平面，Y 13.85 至 18.15，Z 0.17 至 2.65 米，放置 303 × 175 个数学采样点。只取前后两帧都在画内的点。先按当前帧的屏幕坐标取两张图的亮度，再各自按同一空间点的投影取两张图的亮度。均为双线性读数，未移动场景和图像。',限制='参考面用于区分屏幕位移和原帧亮度变化，并非所有物体都在这个平面上。人体运动、遮挡、细微视差、反射或采样噪声可以留下差值。不能据此认定镜头舒适性通过。',全幅最高=high,记录=marks)
    report=ev/'walk_turn.json'
    if report.exists():assert load('walk_turn')==summary
    else:
        with report.open('x',encoding='utf8')as stream:json.dump(summary,stream,ensure_ascii=False,indent=2)
    print('转向段',high,flush=True)
if __name__=='__main__':main()
