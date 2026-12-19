"""从第 52 帧真实求值三角面选择接触近检位置。该镜头只看托底和松手，不取代 H。"""
from framing import *
source=EV/'FrameMesh3'
d=read(source/'source.json')
alpha=np.array(Image.open(BIN/'Textures/T_SC_Leaf_RGBA.png').convert('RGBA'))[:,:,3].copy()
assert sha(source/'Source.npz')==d['Source']['缓存摘要']
with np.load(source/'Source.npz')as f:
    xyz=f['xyzuv'];codes=f['codes']
sel=(xyz[:,:,0].max(1)>-15.5)&(xyz[:,:,0].min(1)<-12.8)&(xyz[:,:,2].min(1)<2.5)&(xyz[:,:,1].max(1)>15.45)&(xyz[:,:,1].min(1)<17.3)
xyz=xyz[sel];codes=codes[sel]
aim=np.array([-14.045,16.24,1.216])
scale=.5/np.tan(radians(44))
rows=[]
out=EV.parent/'v007'
for x in np.arange(-14.48,-13.65,.06):
    eye=np.array([round(float(x),2),15.545,1.035])
    axis=norm(eye-aim)
    side=norm(np.cross([0.,0.,1.],axis))
    up=norm(np.cross(axis,side))
    c=np.eye(4);c[:3,:3]=np.stack([side,up,axis],axis=1)
    c[:3,3]=eye
    face,pane,_,_=project(xyz,c,codes,960,540,scale,.01,650,alpha,bits())
    block=[int((face==n).sum())for n in range(13,17)]
    low=np.where(face==13)[0]
    mask=(face==15)&(np.arange(540)[:,None]>np.min(low)+.8*np.ptp(low))
    value=int(mask.sum())
    rows.append(dict(光心=eye.tolist(),纸袋和三手=block,袋下方托手像素=value,最小值=min(block[1:]),屏幕外余量上下=[int(min(low)),539-int(max(low))]))
    print(eye[0],block,value,rows[-1]['屏幕外余量上下'],flush=True)
rec(out/'contact_angles.json',dict(目标=aim.tolist(),投影='固定第 52 帧的接触近检。只改变 X 与相应看向同一目标的朝向。水平 88°。筛选柜台附近 3 米范围求值面，记录纸袋、捏口、托底、扶侧可见像素及上下留白。独立近检不替代玩家视角，最后按实际受光图判读。',输入=d['Source']['缓存摘要'],记录=rows))
