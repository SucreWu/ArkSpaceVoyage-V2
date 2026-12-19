"""比较同一陈列的逐像素覆盖和各次实拍。局部复拍与原幅分别计数。"""
from counter_compare import *
def getmask(rep,key,level):
    a=rep['镜头'][key][level]
    p=EV/a['分区']
    assert sha(p)==a['分区摘要']
    return np.asarray(Image.open(p))
def run(name):
    meta=read(source/'source.json')
    full=source/'Exchange.npz'
    prior=read(EV/'MixMask.json')
    assert sha(full)==meta['Exchange']['缓存摘要']==prior['输入']
    ref=EV/'Kit/Textures/T_SC_Leaf_RGBA.png'
    assert meta['叶片遮罩']==sha(ref)
    alpha=np.asarray(Image.open(ref).convert('RGBA'))[:,:,3].copy()
    stats=cost()['方案']['Mixed']
    v,t=geometry(stats,EV/'Crust')
    a,b=geometry(stats,EV/'Matte')
    assert np.array_equal(v,a)and np.array_equal(t,b)and len(t)==19988
    with np.load(full)as f:
        xyz=f['xyzuv']
        terms=f['codes']
        take=np.isin(terms//4,[2,13,24])
        i=int(np.flatnonzero(take)[0])
        without=xyz[~take]
        labels=terms[~take]
        raw=np.concatenate([without[:i],v,without[i:]])
        codes=np.concatenate([labels[:i],t,labels[i:]])
    report=dict(原分区=sha(EV/'MixMask.json'),原帧=sha(full),档位=sha(EV/'MixCheck.json'),控制组={k:sha(EV/('Read'+k+'.json'))for k in ('Crust','Matte')},几何相同=True,总三角面=len(t),镜头={},说明='每帧 1920 × 1080。与上次逐像素的街景深度、透明规则、光心和动作一致。统计六只盘含陈列物的可见像素。两件新原型只用于四只盘。两次候选的三角形逐点相等，法线不同。')
    out=EV/name
    out.mkdir(exist_ok=True)
    assert not any(out.iterdir())and not(EV/(name+'.json')).exists()
    for key in cams:
        cam=meta['相机'][key]
        face,pane,_,_=project(raw,np.array(cam['world']),codes,1920,1080,cam['focalRatio'],cam['near'],cam['far'],alpha,bits())
        before=getmask(prior,key,'All')
        middle=getmask(prior,key,'Mixed')
        changed=face==20
        left=info(before==1,middle==1)
        right=info(before==1,changed)
        assert np.array_equal(middle==2,face==22)
        # 既有表格逐步切换，中级盘改完再改杯。改杯时托盘的像素应当原样保留。
        assert np.array_equal(middle==1,getmask(prior,key,'Trays')==1)
        assert all(prior['镜头'][key]['Trays']['托盘'][k]==num for k,num in left.items())
        path=out/(key+'.png')
        section=Image.fromarray(np.where(changed,1,np.where(face==22,2,0)).astype(np.uint8))
        section.putpalette([18,34,38,240,164,77,96,208,200])
        section.save(path)
        ratio=1.-right['轮廓改变量']/left['轮廓改变量']
        report['镜头'][key]=dict(旧中级=left,新中级=right,变化减少比例=round(ratio,5),杯组像素不变=True,分区=path.relative_to(EV).as_posix(),分区摘要=sha(path))
        print('投影',key,left['轮廓改变量'],right['轮廓改变量'],round(100*ratio,2),flush=True)
    rec(EV/(name+'.json'),report)
def rgb(path,digest):
    assert digest==sha(path)
    return np.asarray(Image.open(path).convert('RGB'),np.int16)
def diff(a,b,mask):
    dist=np.abs(a-b)[mask]
    mx=dist.max(axis=1)
    return dict(像素=len(dist),绝对均差=round(float(dist.mean()),4),任一通道差超过24=int((mx>24).sum()),第95百分位=round(float(np.percentile(mx,95)),3))
def compare(frames,mask,full,output):
    clips=read(EV/(frames+'.json'))
    prior=read(EV/'MixMask.json')
    measure=read(EV/(mask+'.json'))
    assert sha(EV/'MixMask.json')==measure['原分区']
    assert clips['来源']==sha(SRC/'SC_Service.blend')
    report=dict(局部试验=sha(EV/(frames+'.json')),分区=sha(EV/(mask+'.json')),实测={},说明='整幅和局部分开。轮廓取首级、原中级和新中级托盘投影的并集，统一用 8 位显示色 RGB。取局部的亮度时首级从全幅读同位置，各次局部试拍只改变陈列及自身法线，局部切边的降噪可能与全图不同。颜色差同时包含间接光和玻璃。D、H 原中级从 MixCups 取，B、G 取 MixTrays，后两处杯组分别只有 0 和 1 个可见像素。')
    if full!='probe':
        tag=read(EV/'shelf.json')['选用']
        report.update(备选=tag,实拍=sha(EV/(full+'.json')),档位=sha(EV/'shelf.json'))
        views={item['镜头']:item for item in read(EV/(full+'.json'))}
        assert set(views)==set(cams)
    for k in cams:
        area=measure['镜头'][k]
        path=EV/area['分区']
        assert area['分区摘要']==sha(path)
        union=(np.asarray(Image.open(path))==1)|(getmask(prior,k,'All')==1)|(getmask(prior,k,'Mixed')==1)
        x,y,w,h=clips['原幅窗口'][k]
        box=np.s_[y:y+h,x:x+w]
        assert union.sum()==union[box].sum()
        _,digest,high=read_shot('Service',k)
        row=report['实测'][k]=dict(首级=digest,区域=[x,y,w,h],局部={})
        for model in ('Mixed','Crust','Matte'):
            p=EV/frames/(model+'_'+k+'.png')
            arr=rgb(p,clips['图像'][p.name]['摘要'])
            assert arr.shape==(h,w,3)
            row['局部'][model]=diff(high[box],arr,union[box])
        print(k,'局部',[(q['绝对均差'],q['任一通道差超过24'])for q in row['局部'].values()],flush=True)
        if full=='probe':continue
        ori='MixCups' if k in 'DH'else 'MixTrays'
        _,digest,middle=read_shot(ori,k)
        raw=views[k]
        assert raw['输入']==read(EV/'shelf.json')['装配']and raw['采样']==8
        after=rgb(EV/full/(k+'.png'),raw['摘要'])
        assert after.shape==middle.shape==high.shape
        row['原幅']=dict(原中级=diff(high,middle,union),新中级=diff(high,after,union),初始=digest,选用=raw['摘要'])
        print(k,'原幅',[(row['原幅'][stage]['绝对均差'],row['原幅'][stage]['任一通道差超过24'])for stage in ('原中级','新中级')],flush=True)
    rec(EV/(output+'.json'),report)
if __name__=='__main__':
    if sys.argv[1]=='mask':run(sys.argv[2])
    else:compare(*sys.argv[1:])
