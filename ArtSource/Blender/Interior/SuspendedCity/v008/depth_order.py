"""复现并检查街面与底板共面。只切换两组面的提交顺序，比较最前一层的实际分类。"""
from bed import make
from compare_lod import *
from PIL import Image
def check():
    report=read(EV/'mount.json')
    assert report['装配']==sha(SRC/'SC_Mount.blend')
    source_record=read(source/'source.json')
    a=source/'Exchange.npz'
    assert sha(a)==source_record['Exchange']['缓存摘要']
    p,t,table=make()
    assert table==read(BIN/'mount.json') and sha(BIN/'mount.json')==report['开槽数据']
    old=read(EV/'framing_check.json')
    with np.load(a)as f:points=f['xyzuv'];codes=f['codes']
    base=np.ones(len(codes),bool)
    for d in range(3):base&=np.isin(points[:,:,d],p[:8,d]).all(axis=1)
    assert int(base.sum())==12 and np.all(codes[base]==4)
    # 旧件与修正版依据同一批实际顶点，先移出主街面与亭子，按两个顺序分别测试。
    mask=np.isin(codes//4,sets['Kiosk'])
    keep=~base&~mask
    rest=points[keep];flags=codes[keep]
    patch=np.zeros((len(t),3,5),np.float32)
    patch[:,:,:3]=p[t]
    variants={'起初':points[base],'嵌平':patch}
    alpha=np.array(Image.open(BIN/'Textures/T_SC_Leaf_RGBA.png').convert('RGBA'))[:,:,3].copy()
    output=EV/'DepthOrder'
    output.mkdir(exist_ok=True)
    data=dict(说明='正序让亭先于地面参与深度比较，反序只交换亭和地面的先后。用第 52 帧相机和求值三角面，单样本、32 位逆深度。两次中最近物体所属类别变化的像素数表示不稳定范围，不是渲染器或硬件闪烁次数。每种顺序都保留原始颜色图。',计算='先验证装配口沿与三个 GLB 重合，再换掉街面的 12 个原始三角形。只替换街面外观，保留支撑和材质。橙色标记换序后归属变化的像素。',初始投影摘要=sha(source/'Exchange.npz'),装配母版=report['装配'],脚本=sha(Path(__file__)),对照={})
    for level in (0,1,2):
        item,cat,_=shapes('Kiosk',level)
        if level==0:assert np.array_equal(item,points[mask]) and np.array_equal(cat,codes[mask])
        for view in ['H','G','D','B','BWide','GWide']:
            cam=source_record['相机'][view[0]]
            w,h=(2400,1350)if view.endswith('Wide') else(1920,1080)
            label=view+'_'+str(level)
            entry=dict(镜头=view,级别=level)
            for which,floor in variants.items():
                pair=[]
                floor_tags=np.full(len(floor),4,np.uint8)
                for order in (0,1):
                    groups=[(item,cat),(floor,floor_tags)]
                    if order:groups.reverse()
                    xyz=np.concatenate([groups[0][0],groups[1][0],rest])
                    cls=np.concatenate([groups[0][1],groups[1][1],flags])
                    face,_,_,_=project(xyz,np.array(cam['world']),cls,w,h,cam['focalRatio'],cam['near'],cam['far'],alpha,bits())
                    off=(h-1080)//2
                    pair.append(face[off:off+1080])
                m,n=pair
                change=m!=n
                a1=change&np.isin(m,[1,2])&np.isin(n,[1,2])
                count=int(change.sum())
                y,x=np.where(change)
                row=dict(变化像素=count,地面和亭之间=int(a1.sum()),范围=[int(x.min()),int(y.min()),int(x.max()),int(y.max())]if count else None)
                if level==0:
                    prefix='Before'if which=='起初'else'After'
                    # 只对照亭和主街面，其他类别的前后顺序变化另计。
                    refimage=np.asarray(Image.open(EV/('Framing_Check/Exchange_'+view+'.png')))
                    row['对原分类的不同像素']=int(np.count_nonzero(refimage!=m))
                    diagnostic=np.where(change,2,np.where(np.isin(m,[2,13]),1,0)).astype(np.uint8)
                    img=Image.fromarray(diagnostic)
                    img.putpalette([23,48,55,79,118,120,255,139,56])
                    dst=output/(prefix+'_'+view+'.png')
                    if not dst.exists():img.save(dst)
                    assert np.array_equal(diagnostic,np.array(Image.open(dst)))
                    row['诊断图']=dst.relative_to(EV).as_posix()
                    row['图像摘要']=sha(dst)
                entry[which]=row
            print(label,entry['起初']['变化像素'],entry['嵌平']['变化像素'],entry['起初'].get('对原分类的不同像素'),flush=True)
            data['对照'][label]=entry
    assert data['对照']['H_0']['起初']['变化像素']==11314
    rec(EV/'depth_order.json',data)
if __name__=='__main__':check()
