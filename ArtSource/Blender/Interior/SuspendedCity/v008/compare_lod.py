"""用每个 GLB 的真实顶点和实例变换复核换级，按同一视野区分轮廓变化和明暗变化。"""
from framing import *
from decode import read_glb
sets={'Tree':[3,4,5,21],'Kiosk':[2,13,24],'Home':[19,26],'Guard':[6,23]}
steps={'Tree':['B','A'],'Kiosk':['B','G','H'],'Home':['J'],'Guard':['A','F1']}
source=EV/'FrameMesh3'
def shapes(name,idx):
    listing=read(BIN/'instances.json')
    models={m['id']:m for m in listing['models']}
    data=[]
    names={}
    for instance in listing['instances']:
        if instance['sourceCollection']!=name:continue
        model=instance['model']
        file=models[model]['lod'][idx]
        full=BIN/file['uri']
        meta=read(full.with_suffix('.json'))
        assert sha(full)==file['sha256']==meta['sha256']
        origin=np.array(instance['translation'],np.float32)
        angle=radians(instance['angleZ'])
        transform=np.array([[cos(angle),-sin(angle),0],[sin(angle),cos(angle),0],[0,0,1]],np.float32)
        doc,prim,tex=read_glb(full)
        names[instance['id']]=dict(三角面=meta['triangles'],摘要=meta['sha256'],分件数=len(meta['parts']))
        for p,(v,ix)in enumerate(prim):
            slot=doc['materials'][p]['name']
            mode=int(slot.endswith('_Foliage'))
            glass=slot.endswith('_Glass')
            if name=='Tree':key=5 if model=='Pool'else (4 if mode else 3)
            elif name=='Kiosk':key=13 if model=='Bag'else (24 if glass else 2)
            elif name=='Guard':key=23 if glass else 6
            elif name=='Home':key=26 if glass else 19
            point=np.zeros((len(ix),3,5),np.float32)
            point[:,:,:3]=(v['POSITION']@transform.T+origin)[ix]
            if mode:point[:,:,3:5]=v['TEXCOORD_0'][ix]
            data.append((point,np.full(len(ix),key*4+mode,np.uint8)))
    assert data
    return np.concatenate([t[0]for t in data]),np.concatenate([t[1]for t in data]),names
def metrics(image,classes):
    face,pane=image
    return np.isin(face,classes)|np.isin(pane,classes)
def info(a,b):
    other=(~a)&b
    changed=a^b
    return dict(首级像素=int(a.sum()),该级像素=int(b.sum()),重合=int((a&b).sum()),丢失=int((a&(~b)).sum()),新增=int(other.sum()),轮廓改变量=int(changed.sum()),交并比=round(float((a&b).sum()/max(1,(a|b).sum())),6))
def compute():
    out=EV/'LodMasks'
    out.mkdir(exist_ok=True)
    d=read(source/'source.json')
    q=read(EV/'framing_check.json')
    leaf=BIN/'Textures/T_SC_Leaf_RGBA.png'
    assert d['Exchange']['缓存摘要']==sha(source/'Exchange.npz')and d['叶片遮罩']==sha(leaf)
    alpha=np.array(Image.open(leaf).convert('RGBA'))[:,:,3].copy()
    with np.load(source/'Exchange.npz')as f:xyz=f['xyzuv'];codes=f['codes']
    record=dict(输入=d['Exchange']['缓存摘要'],说明='基于 FrameMesh3 的回读街景。测试组改从 GLB 原始坐标和实例表还原，未被换级的对象、镜头和时刻固定。重新投影的首级先与已有 Blender 分类图对照。透明玻璃按最前一层计算。轮廓由玻璃与不透明部分取并集。换级后新增或丢失的像素只计所选组，不计二次投影或反光。',口径='除 F1 为 1600 × 900，其余为 1920 × 1080。第 52 帧。数值不能替代正常视距观感。',原型={},镜头={},脚本=sha(Path(__file__)))
    for name,views in steps.items():
        keep=~np.isin(codes//4,sets[name])
        rest=xyz[keep]
        flags=codes[keep]
        old={}
        for level in range(3):
            item,cat,desc=shapes(name,level)
            if level==0:assert len(item)==len(codes)-int(keep.sum())
            record['原型'][name+str(level)]=desc
            # 按实景中 GLB 在街面之前的原始顺序组装。反向顺序另交接缝检查。
            pivot=int(np.flatnonzero(~keep)[0])
            if level==0:
                assert np.array_equal(item,xyz[~keep]) and np.array_equal(cat,codes[~keep]),name
            points=np.concatenate([rest[:pivot],item,rest[pivot:]])
            tags=np.concatenate([flags[:pivot],cat,flags[pivot:]])
            for view in views:
                width=1600 if view=='F1'else 1920
                cam=d['相机'][view]
                face,pane,_,_=project(points,np.array(cam['world']),tags,width,width*9//16,cam['focalRatio'],cam['near'],cam['far'],alpha,bits())
                mask=metrics((face,pane),sets[name])
                tag=view+'_'+name+'_'+str(level)
                data={'组别':name,'镜头':view,'级别':level}
                if not level:
                    if view!='F1':
                        prev=EV/('Framing_Check/Exchange_'+view+'.png')
                        assert q['Exchange'][view]['文件摘要']==sha(prev)
                        mismatch=int(np.count_nonzero(np.asarray(Image.open(prev))!=face))
                        data['首级与Blender投影不同像素']=mismatch
                        assert mismatch==0,(view,mismatch)
                    old[view]=mask
                data.update(info(old[view],mask))
                data['细项']=count(face)
                data['透明']=count(pane)
                dest=out/(tag+'.png')
                img=Image.fromarray(old[view].astype(np.uint8)*2+mask.astype(np.uint8))
                img.putpalette([19,41,48,59,176,166,237,142,95,224,228,210])
                if not dest.exists():img.save(dest)
                assert np.array_equal(np.asarray(img),np.asarray(Image.open(dest)))
                data['遮罩摘要']=sha(dest)
                record['镜头'][tag]=data
                print(tag,'轮廓差',data['轮廓改变量'],'交并比',data['交并比'],'重投影差',data.get('首级与Blender投影不同像素'),flush=True)
    rec(EV/'lod_mask.json',record)
def compare():
    study=read(EV/'Steps.json')
    finish=read(EV/'surface_study.json')
    masks=read(EV/'lod_mask.json')
    assert masks['脚本']==sha(Path(__file__))
    assert study['母版']==finish['母版'] and study['回读']==finish['初始回读'] and study['适配']==finish['适配脚本']
    assert len(study['画面'])==16
    rows=[]
    for sample in study['画面']:
        name,key,lod=sample['组别'],sample['镜头'],sample['级别']
        shot=key+'_'+name+'_'+str(lod)
        levels=masks['镜头'][shot]
        base=EV/('ReadyDetail'if key=='F1'else 'Ready')/(key+'.png')
        reference=read(base.with_suffix('.json'))
        assert reference['帧']==sample['帧']==52 and reference['采样']==sample['采样'] and sample['宽']==reference['宽度']
        assert sha(base)==reference['文件摘要']
        source=EV/sample['文件']
        assert sha(source)==sample['摘要'] and sha(SRC/'in_street.py')==sample['脚本']
        overlay=EV/'LodMasks'/(shot+'.png')
        assert sha(overlay)==levels['遮罩摘要']
        zone=np.asarray(Image.open(overlay))
        d=np.abs(np.asarray(Image.open(base).convert('RGB'),np.int16)-np.asarray(Image.open(source).convert('RGB'),np.int16))
        peak=d.max(2)
        def result(g):
            total=int(g.sum())
            return dict(像素=total,任意通道超过8=int((peak[g]>8).sum()),任意通道超过24=int((peak[g]>24).sum()),平均绝对差=round(float(d[g].mean()),4)if total else None)
        meshes=masks['原型'][name+str(lod)]
        for item,k in meshes.items():assert sample['实例'][item+'_L'+str(lod)]['三角面']==k['三角面']
        row=dict(名称=shot,级别=lod,基准=reference['文件摘要'],对照=sample['摘要'],轮廓改变量=levels['轮廓改变量'],交并比=levels['交并比'],两级并集=result(zone!=0),轮廓内公共区=result(zone==3),背景与其他=result(zone==0))
        rows.append(row)
        print(shot,'轮廓改变量',levels['轮廓改变量'],'两级并集像素及差异',row['两级并集'],flush=True)
    rec(EV/'lod_street.json',dict(口径='同组仅改动一个级别。两张原图的 RGB 按 0 到 255 计，逐通道算绝对差。轮廓内公共区是两版的可见像素交集。两级并集包含增减的外沿，背景与其他包括投影、反光、间接照明、采样与降噪的变化。',原图报告=sha(EV/'Steps.json'),轮廓报告=sha(EV/'lod_mask.json'),试验=rows))
if __name__=='__main__':
    if 'compare'in sys.argv:compare()
    else:compute()
