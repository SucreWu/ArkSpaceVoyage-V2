"""同样的视线分别比较玻璃法线、海面侧接和柜罩材质。图像测值不代替观察。"""
from contrast import *
from itertools import product
def project_point(x,cam):
    matrix=np.asarray(cam['world'])
    local=(np.asarray(x)-matrix[:3,3])@matrix[:3,:3]
    depth=-local[:,2:]
    assert (depth>cam['near']).all()
    return local[:,:2]*[1,-1]*cam['focalRatio']*1920/depth+[960,540]
def summary(mask,images):
    if not mask.any():return dict(像素=0)
    values=[v[mask]for v in images]
    return dict(像素=len(values[0]),显示均值=[round(float(v.mean()),3)for v in values],相邻平均绝对差=[round(float(abs(x-y).mean()),4)for x,y in zip(values,values[1:])],相邻差超过二十四=[int((abs(x-y)>24).sum())for x,y in zip(values,values[1:])])
def compute(k,world,maps,faces):
    camera=world['相机'][k]
    box=next(q[5]for q in SURVEY['对象']if q[0]=='Clerk_Profile')
    corners=project_point(list(product(*box)),camera)
    a,b=np.maximum(0,np.floor(corners.min(axis=0)).astype(int))
    x,y=np.minimum([1920,1080],np.ceil(corners.max(axis=0)).astype(int))
    centres=project_point(faces['眼和头心'],camera)
    f=EV/'Framing_Check'/('Exchange_'+k+'.png')
    assert maps['Exchange'][k]['文件摘要']==sha(f)
    with Image.open(f)as im:layer=np.asarray(im)
    assert layer.shape==(1080,1920)
    valid=np.zeros_like(layer,bool)
    valid[b:y,a:x]=True
    profile=valid&(layer==18)
    eyes=np.zeros_like(valid)
    ps=2.+np.linalg.norm(centres[1]-centres[0])*.3
    for ax,ay in centres[:2]:
        eyes[max(0,int(ay-ps)):int(ay+ps+1),max(0,int(ax-ps)):int(ax+ps+1)]=True
    keys=['Mounted']+(['Ward']if k in ('H','G')else [])+['Fitted','Glazed']
    files=[choose(d,k)for d in keys]
    images=[luminance(p)for p in files]
    assert all(v.shape==valid.shape for v in images)
    plots={'头部框内店员':profile,'眼周局部':eyes&profile,'纸袋':layer==13,'店员捏口':layer==14,'顾客托底':layer==15,'顾客扶侧':layer==16,'亭体':layer==2}
    if k in ('G','H'):
        left,top,right,low={'G':(18,701,180,790),'H':(440,379,660,553)}[k]
        glass=np.zeros_like(valid)
        glass[top:low,left:right]=True
        plots['柜罩矩形']=glass
    row=dict(头部框=list(map(int,[a,b,x,y])),双眼投影=centres[:2].round(2).tolist(),眼周半边像素=round(float(ps),2),图组=keys,文件=[p.relative_to(EV).as_posix()for p in files],摘要=[sha(p)for p in files],测量={name:summary(mask,images)for name,mask in plots.items()})
    print(k,row['头部框'],[(t,row['测量'][t].get('显示均值',[]))for t in ['头部框内店员','眼周局部','纸袋','柜罩矩形']if t in row['测量']],flush=True)
    return row
def verify():
    survey=read(EV/'FrameMesh3/source.json')
    index=read(EV/'framing_check.json')
    face=read(EV/'facescan.json')
    assert face['输入']==survey['母版']==sha(PREV)
    assert survey['采样帧']==52 and index['原始数据']==sha(EV/'FrameMesh3/source.json')
    ward=read(EV/'Ward.json')
    assert ward['原装配']==sha(SRC/'SC_Mount.blend')
    assert ward['回读']==sha(SRC/'SC_Kit.blend')
    for w in ward['画面']:
        assert sha(choose('Ward',w['镜头']))==w['复拍']and sha(choose('Mounted',w['镜头']))==w['原图']
    for group,model in [('Mounted','SC_Mount'),('Fitted','SC_Fit'),('Glazed','SC_Glazing')]:
        rows=read(EV/(group+'.json'))
        assert {r['镜头']for r in rows}==set('GHBD')
        for r in rows:
            assert r['输入']==sha(SRC/(model+'.blend'))and r['横向像素']==1920 and r['采样']==8
            assert r['摘要']==sha(choose(group,r['镜头']))
    assert read(EV/'pane.json')['输入']==sha(SRC/'SC_Fit.blend')
    views={k:compute(k,survey,index,face)for k in 'GHBD'}
    data=dict(条件='1920 × 1080，固定 88°。Blender 的同一时刻、第 52 帧、8 次采样，灯光、曝光和几何位置固定。G 与 H 按顺序仅改柜罩法线和切线，再改水片侧沿，再改柜罩玻璃材质。B 与 D 只有最后一组为纯材质单变量。',测区='店员头部取原始 Clerk_Profile 包围盒投影内标签 18 的像素。眼区用两个围绕眼心的小方块与该范围相交。使用原试装几何的透射前投影，不能识别五官，折射后会错位。柜罩矩形含其他物体。手与纸袋的分类仅表示落点。显示亮度为 Pillow 的灰度转换，0 至 255，光线噪声与去噪同样会影响差分。',视线=sha(EV/'facescan.json'),材质=sha(EV/'pane.json'),机位=views)
    rec(EV/'optic_check.json',data)
if __name__=='__main__':verify()
