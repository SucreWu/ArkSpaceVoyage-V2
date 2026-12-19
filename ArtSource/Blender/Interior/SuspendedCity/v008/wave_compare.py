"""核对同帧水片复拍。放大诊断先看背景是否透出，再在玩家原幅与浪内近检对照 9 种搭配。"""
from inventory import *
from PIL import Image
def rgb(path):return np.asarray(Image.open(path).convert('RGB'),np.int16)
def gap():
    raw=read(EV/'RimGap.json')
    assert raw['帧']==196 and raw['脚本']==sha(SRC/'join_probe.py')
    assert raw['来源']==sha(EV/'join_check.json')
    results=[]
    for row in raw['输出']:
        path=EV/row['路径']
        assert row['摘要']==sha(path)
        c=rgb(path)
        pixels=(c[:,:,0]>200)&(c[:,:,1]<140)&(c[:,:,2]<100)
        results.append(dict(路径=row['路径'],橙色背景像素=int(pixels.sum()),中心列=int(pixels[:,c.shape[1]//2].sum()),单列最高=int(np.max(pixels.sum(axis=0)))))
    assert results[0]['橙色背景像素']>0 and not results[1]['橙色背景像素']
    result=dict(说明='只针对 RimGap 中正交放大的诊断片。按 RGB 整数 R>200、G<140、B<100 提取背景，不把像素换算成街面可见面积。',证据=sha(EV/'RimGap.json'),对照=results)
    fixed(EV/'gap_pixels.json',result)
    print('放大诊断背景',results)
def load_row(q,root):
    for k,d in q['图像'].items():assert sha(root/k)==d
    key=q['镜头']+'_'+q['近远']
    mask=[]
    for p in ['Near','Far']:
        image=np.asarray(Image.open(root/(key+'_'+p+'_0052.png')).convert('L'),np.int16)
        mask.append(image>80)
    assert not (mask[0]&mask[1]).any()
    cover=np.array(mask)
    return rgb(root/(key+'.png')),cover
def compare(tag):
    d=read(EV/(tag+'.json'))
    assert d['装配']==read(EV/'mount.json')['装配']
    assert d['拼接']==sha(SRC/'SC_Joined.blend')
    assert d['脚本']==sha(SRC/'wave_street.py')
    rows=d['画面'];out={}
    for view in ['W2','B','A']:
        entries=[r for r in rows if r['镜头']==view]
        assert entries and entries[0]['近远']=='00'
        shots={r['近远']:r for r in entries}
        path=EV/tag
        img,ids=load_row(entries[0],path)
        out[view]=[]
        order=[]
        for n,q in enumerate(entries):
            step=q['近远']
            assert q['帧']==52 and all(q[k]==entries[0][k]for k in ('像素宽高','种子','曝光','采样','视场'))
            frame,view_ids=load_row(q,path)
            def diff(a,x,b,y):
                same=x.any(axis=0)&y.any(axis=0)
                ld=np.abs(a-b)
                region=ld[same]
                assert len(region)>0,(view,step)
                return dict(共区像素=len(region),共区平均绝对差=round(float(region.mean()),5),共区任意颜色通道相差超过24=int(np.count_nonzero(region.max(1)>24)),共区差值P95=round(float(np.percentile(region.max(1),95)),4),所属片变化像素=int(np.sum((x!=y).any(axis=0))),覆盖外沿变化像素=int(np.sum(x.any(axis=0)^y.any(axis=0))))
            before=step if n==0 else entries[n-1]['近远']
            ref,mask=load_row(shots[before],path)
            entry=dict(近远=step,近片可见像素=int(view_ids[0].sum()),远片可见像素=int(view_ids[1].sum()),前一个搭配=before,与前组相比=diff(frame,view_ids,ref,mask),与双首级相比=diff(frame,view_ids,img,ids),文件=q['图像'])
            out[view].append(entry)
            order.append(step)
        if tag=='Ridge':assert len(set(order))==9 and len(rows)==27
        print(view,[(n['近远'],n['近片可见像素'],n['远片可见像素'],n['与双首级相比']['覆盖外沿变化像素'],n['与双首级相比']['共区任意颜色通道相差超过24'])for n in out[view]])
    fixed(EV/(tag+'_compare.json'),dict(来源=sha(EV/(tag+'.json')),说明='逐帧用 Cycles 的物件 ID 通道取两片的首个可见位置。共区是两幅都属于水片的像素。按 RGB 0 至 255 求差，仍有降噪、反射和阴影变化。切换时 A 和 B 沿用原玩家相机，W2 另设浪内检视。首级与次级都只在第 52 帧复拍，动态另看 join_check。',组别=out))
if __name__=='__main__':
    gap()
    for name in sys.argv[1:]:compare(name)
