"""将同包中的托盘和杯具独立投到既定的街景深度中，对照可见轮廓和原幅颜色。"""
from compare_lod import source,info
from framing import *
from decode import read_glb
objects={20:'托盘',22:'杯组'}
cams='BGDH'
def cost():
    doc=read(EV/'MixCheck.json')
    assert doc['来源']==sha(EV/'Kit/instances.json')
    assert doc['原始行程']==sha(EV/'kit_movement.json')
    return doc
def geometry(choice,stage=None):
    kit=EV/'Kit'
    data=read(kit/'instances.json')
    table={q['id']:q for q in data['models']}
    meshes=[]
    for row in data['instances']:
        if row['sourceCollection']!='Kiosk':continue
        name=row['model']
        cfg=choice['选用'][row['id']]
        assert row['translation']==cfg['枢轴']and row['angleZ']==cfg['方位']
        lod=table[name]['lod'][cfg['级别']]
        raw=kit/lod['uri']
        assert lod['sha256']==sha(raw)==cfg['摘要']
        if stage and name in ('Tray_Bun','Tray_Roll'):
            assert cfg['级别']==1
            raw=stage/lod['uri']
            new=read(raw.with_suffix('.json'))
            assert new['key']==name and new['sha256']==sha(raw)and new['lod']==1
        doc,parts,_=read_glb(raw)
        off=np.asarray(row['translation'],np.float32)
        ang=radians(row['angleZ'])
        turn=np.array([[cos(ang),-sin(ang),0],[sin(ang),cos(ang),0],[0,0,1]],np.float32)
        for j,(attrs,f)in enumerate(parts):
            if name.startswith('Tray_'):group=20
            elif name=='Cup':group=22
            elif name=='Bag':group=13
            else:group=24 if doc['materials'][j]['name'].endswith('_Glass')else 2
            v=np.zeros((len(f),3,5),np.float32)
            v[:,:,:3]=(attrs['POSITION']@turn.T+off)[f]
            meshes.append((v,np.full(len(f),4*group,np.uint8)))
    return np.concatenate([a for a,b in meshes]),np.concatenate([b for a,b in meshes])
def masks(folder):
    original=source/'Exchange.npz'
    meta=read(source/'source.json')
    image=EV/'Kit/Textures/T_SC_Leaf_RGBA.png'
    assert meta['Exchange']['缓存摘要']==sha(original)and meta['叶片遮罩']==sha(image)
    sha0=read(EV/'framing_check.json')['Exchange']
    alpha=np.asarray(Image.open(image).convert('RGBA'))[:,:,3].copy()
    with np.load(original)as f:
        xyz=f['xyzuv']
        terms=f['codes']
    assert not np.isin(terms//4,list(objects)).any()
    select=np.isin(terms//4,[2,13,24])
    i=int(np.flatnonzero(select)[0])
    keep=xyz[~select]
    other=terms[~select]
    base={}
    result=dict(输入=sha(original),成本=sha(EV/'MixCheck.json'),方法='取首轮空文件回读的街景遮挡，使用试装包真实网格替换整个亭组。人物、定格、光心与 1920 × 1080 画幅固定。只比较同一机位的托盘和杯具可见面积，玻璃单列，未模拟折射。亭底视觉槽与两侧水片不在统计范围。颜色差另看原幅实渲。',镜头={k:{}for k in cams})
    root=EV/folder
    root.mkdir(exist_ok=False)
    for tag,setup in cost()['方案'].items():
        shape,code=geometry(setup)
        assert len(code)==setup['合计三角面']
        if tag=='All':
            assert np.array_equal(shape,xyz[select])
            collapsed=np.where(np.isin(code//4,list(objects)),8,code)
            assert np.array_equal(collapsed,terms[select])
        points=np.concatenate((keep[:i],shape,keep[i:]))
        used=np.concatenate((other[:i],code,other[i:]))
        for k in cams:
            cam=meta['相机'][k]
            face,pane,_,_=project(points,np.array(cam['world']),used,1920,1080,cam['focalRatio'],cam['near'],cam['far'],alpha,bits())
            if tag=='All':
                f=EV/('Framing_Check/Exchange_'+k+'.png')
                assert sha0[k]['文件摘要']==sha(f)
                back=np.where(np.isin(face,list(objects)),2,face)
                assert np.array_equal(back,np.asarray(Image.open(f)))
            report=result['镜头'][k][tag]={}
            for g,key in objects.items():
                sel=face==g
                before=base.get((k,g),sel)
                row=info(before,sel)
                y,x=np.nonzero(sel|before)
                if len(x):
                    row['范围']=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
                row['隔着玻璃']=int(((pane==24)&sel).sum())
                report[key]=row
                base[k,g]=sel
            labels=np.where(face==20,1,np.where(face==22,2,0)).astype(np.uint8)
            path=root/(k+'_'+tag+'.png')
            mask=Image.fromarray(labels)
            mask.putpalette([18,34,38,240,164,77,96,208,200])
            mask.save(path)
            report['分区']=path.relative_to(EV).as_posix()
            report['分区摘要']=sha(path)
            print(tag,k,[(r,report[r]['该级像素'],report[r]['轮廓改变量'],report[r].get('范围'))for r in objects.values()],flush=True)
    rec(EV/(folder+'.json'),result)
def read_shot(group,k):
    data=read(EV/('ServiceViews.json'if group=='Service'else group+'.json'))
    path=EV/group/(k+'.png')
    if isinstance(data,list):
        row=next(row for row in data if row['镜头']==k)
        digest=row['摘要']
        source=row['输入']
    else:
        digest=data['图像'][path.name]
        source=data['输入']
        row=data['镜头'][k]
        assert row['宽']==1920 and row['高']==1080 and data['帧']==52
        assert data['校验']==sha(EV/'MixCheck.json')
    assert sha(path)==digest and row['采样']==8
    rgb=np.asarray(Image.open(path).convert('RGB'),np.int16)
    assert rgb.shape==(1080,1920,3)
    return source,digest,rgb
def compare(tag,base):
    config=cost()
    measure=read(EV/'MixMask.json')
    assert measure['成本']==sha(EV/'MixCheck.json')
    result=dict(成本=measure['成本'],分区=sha(EV/'MixMask.json'),基准=base,复拍={},说明='在 1920 × 1080 的 Cycles 同机位原图中对照，按单样本投影的两档可见并集取 RGB。数值是 8 位显示色空间中的绝对差。大于 24 指任一通道。玻璃反射、透射、间接光与降噪都会影响局部颜色，区外差异单列。先只换陈列盘及盘中物，再只换两只杯。B 和 G 的杯组投影分别仅有 0 和 1 像素，杯组复拍用 D 和 H。')
    def load_mask(k,g,idx):
        item=measure['镜头'][k][g]
        p=EV/item['分区']
        assert sha(p)==item['分区摘要']
        return np.asarray(Image.open(p))==idx
    def stats(delta,keep):
        arr=delta[keep]
        assert len(arr)>0
        return dict(像素=len(arr),均差=round(float(arr.mean()),4),差值大于24=int(np.count_nonzero(arr.max(1)>24)),百分位95=round(float(np.percentile(arr.max(1),95)),3))
    for v0,v1,a,b,idx,views in [(base,'MixTrays','All','Trays',1,cams),('MixTrays','MixCups','Trays','Mixed',2,'DH')]:
        assert read(EV/(v1+'.json'))['方案']==b
        report=result['复拍'][v1]={}
        for k in views:
            source,digest,frame=read_shot(v0,k)
            source2,digest2,changed=read_shot(v1,k)
            assert source==source2
            x=load_mask(k,a,idx)
            y=load_mask(k,b,idx)
            region=x|y
            diff=np.abs(frame-changed)
            geom=info(x,y)
            check=measure['镜头'][k][b][objects[idx*2+18]]
            assert all(check[t]==v for t,v in geom.items())
            detail=stats(diff,region)
            report[k]=dict(初始=digest,复拍=digest2,母版=source,区域=check['范围'],轮廓=geom,并集=detail,其他=stats(diff,~region))
            print(k,v1,geom['轮廓改变量'],detail,flush=True)
    rec(EV/(tag+'.json'),result)
if __name__=='__main__':
    if sys.argv[1]=='compare':compare(*sys.argv[2:])
    else:masks(sys.argv[1])
