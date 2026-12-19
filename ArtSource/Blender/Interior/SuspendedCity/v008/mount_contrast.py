"""逐面裁剪并检查安装口真实交叠面积，以开槽前后的相同光照原图核对变化位置。"""
from bed import *
from PIL import Image
def clip(shape,i,floor,sign):
    out=[]
    for j,a in enumerate(shape):
        b=shape[(j+1)%len(shape)]
        v=sign*(a[i]-floor)
        q=sign*(b[i]-floor)
        if v>=0:out.append(a)
        if v*q<0:out.append(a+(b-a)*v/(v-q))
    return out
def covered(geom,bounds):
    values=[]
    for row in geom:
        if np.max(abs(row[:,2]))>1.e-10:continue
        points=list(row[:,:2])
        for i in (0,1):
            points=clip(points,i,bounds[0][i],1)
            points=clip(points,i,bounds[1][i],-1)
        area=0.
        for j,a in enumerate(points):
            b=points[(j+1)%len(points)]
            area+=a[0]*b[1]-a[1]*b[0]
        values.append(abs(area)*.5)
    return values
def check_slot():
    p,t,data=make()
    with np.load(EV/'FrameMesh3/Exchange.npz')as src:xyz=src['xyzuv']
    mask=np.ones(len(xyz),bool)
    for j in range(3):mask&=np.isin(xyz[:,:,j],p[:8,j]).all(axis=1)
    assert mask.sum()==12
    bounds=np.array([p[8],p[10]],np.float64)
    raw=covered(xyz[mask,:,:3].astype(float),bounds)
    now=covered(p[t].astype(float),bounds)
    assert abs(sum(raw)-data['原重合面积平方米'])<1.e-8 and sum(now)<1.e-8
    return dict(口径='取 Z 为零的真实街面三角形，用底板剖面截四条边，按鞋带公式累计相交面积。',原面交叠平方米=raw,新面交叠平方米=now,原合计=sum(raw),新合计=sum(now))
def compare():
    measured=check_slot()
    print('初始和当前交叠',measured,flush=True)
    if 'slot' in sys.argv:return
    mount=read(EV/'mount.json')
    assert mount['装配']==sha(SRC/'SC_Mount.blend')==read(EV/'mcp_mount.json')['摘要']
    assert mount['适配']==sha(SRC/'adapt.py')
    assert mount['开槽数据']==sha(BIN/'mount.json')
    assert read(BIN/'mount.json')['通行表摘要']==sha(BIN/'walk.json')
    assert sha(PREV)==mount['母版'] and mount['重组']==sha(SRC/'SC_Exchange.blend')
    differences=[]
    for note in read(EV/'Mounted.json'):
        key=note['镜头']
        previous=read(EV/'Ready'/(key+'.json'))
        assert previous['帧']==52 and previous['宽度']==note['横向像素']==1920 and previous['采样']==note['采样']==8
        a=EV/'Ready'/(key+'.png')
        b=EV/'Mounted'/(key+'.png')
        assert note['摘要']==sha(b) and previous['文件摘要']==sha(a)
        assert note['输入']==mount['装配']
        gap=np.abs(np.asarray(Image.open(a).convert('RGB'),np.int16)-np.asarray(Image.open(b).convert('RGB'),np.int16))
        mask=np.asarray(Image.open(EV/('DepthOrder/Before_'+key+'.png')))==2
        assert gap.shape[:2]==mask.shape
        def result(d):
            return dict(像素数=len(d),平均绝对差=round(float(d.mean()),5),通道差超过8像素=int(np.count_nonzero(d.max(1)>8)),通道差超过24像素=int(np.count_nonzero(d.max(1)>24)))
        differences.append(dict(镜头=key,初始=sha(a),修正=sha(b),共面换序变动区域=result(gap[mask]),画面其余区域=result(gap[~mask])))
        print(key,differences[-1]['共面换序变动区域'])
    assert len(differences)==4
    rec(EV/'mount_contrast.json',dict(方法='开槽前后的两组同机位真实渲染。把原分类提交次序发生变化的像素与画面其余部分分开统计。含采样和间接光变化。原分类图与实际着色图不做相减。',交叠复算=measured,开槽=sha(EV/'mount.json'),检查=sha(EV/'bed_check.json'),复拍=differences))
if __name__=='__main__':compare()
