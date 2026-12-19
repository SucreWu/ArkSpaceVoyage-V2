"""只量上层圆包、下层货架、眼区和袋面。局部复拍只供选择，最后回到全幅交叉核验。"""
from elements import *
from PIL import Image
zones={'G':{'上层圆包':[116,726,158,738],'中层圆包':[126,748,155,754],'眼周':[184,715,192,721]},'H':{'上层圆包':[635,419,685,431],'中层圆包':[666,475,685,485],'下层长包':[636,519,660,528]}}
def grey(p):
    with Image.open(p)as f:return np.asarray(f.convert('L'),np.float32)
def block(view,rect,origin):
    a,b,u,v=rect
    dx,dy=origin
    assert a>=dx and b>=dy and u<=view.shape[1]+dx and v<=view.shape[0]+dy
    return view[b-dy:v-dy,a-dx:u-dx]
def stats(a):return dict(像素=len(a.ravel()),灰度至少160=int((a>=160).sum()),均值=round(float(a.mean()),3),中位=round(float(np.median(a)),3),第九十分位=round(float(np.percentile(a,90)),3))
def section(path,cam,box):
    view=grey(path)
    if view.shape==(1080,1920):x=y=0
    else:
        x,y,w,h=box
        assert view.shape==(h,w),(path,box,view.shape)
    res={name:stats(block(view,r,(x,y)))for name,r in zones[cam].items()}
    matte=np.asarray(Image.open(EV/'Framing_Check'/('Exchange_'+cam+'.png')))
    mask=matte[y:y+view.shape[0],x:x+view.shape[1]]
    loc=read(EV/'MixMask.json')['镜头'][cam]['All']
    source=EV/loc['分区']
    assert sha(source)==loc['分区摘要']
    racks=np.asarray(Image.open(source))[y:y+view.shape[0],x:x+view.shape[1]]
    assert int((racks==1).sum())==loc['托盘']['该级像素']
    res['六只托盘及陈列物']=stats(view[racks==1])
    if np.any(mask==13):res['袋面']=stats(view[mask==13])
    return res
def inspect(tag,k):
    path=EV/tag/(k+'.png')
    full=tag in ('Fitted','Glazed','Service')
    q=read(EV/('ServiceViews.json'if tag=='Service'else tag+'.json'))
    if full:assert sha(path)==next(r['摘要']for r in q if r['镜头']==k)
    else:assert sha(path)==q['图像'][path.name]
    values=section(path,k,None if full else q['画幅'][k])
    print(k,tag,{name:r['均值']for name,r in values.items()},flush=True)
    return dict(组别=tag,摘要=sha(path),同幅=full,局部=values)
def check(tags):
    res={k:[inspect(n,k)for n in tags]for k in ('G','H')}
    if 'RaysG' not in tags and (EV/'RaysG.json').exists():
        lights=read(EV/'RaysG.json')
        values={}
        for ident,name in lights['通道'].items():
            p=EV/'RaysG'/('Combined_'+ident+'_0052.png')
            assert sha(p)==lights['图像'][p.name]
            values[name]=section(p,'G',lights['画幅']['G'])
        res['光源']=values
        print('上层来源',[(k,v['上层圆包']['均值'])for k,v in values.items()if v['上层圆包']['均值']>1])
    if 'Service'in tags:
        q=read(EV/'service.json')
        assert all(a['输入']==q['装配']for a in read(EV/'ServiceViews.json'))
        assert q['输入']==read(EV/'pane.json')['装配']
        data=dict(说明='同机位与投影尺度下比较 8 位显示灰度。局部取固定矩形及原回读纸袋的几何可见像素。货架和眼区含少量邻接像素，不能代替颜色判断、超量程亮度或眼神识别。裁区复拍会影响降噪，复核请看全幅。光组没有相加。',托盘分区=sha(EV/'MixMask.json'),区域说明='六只托盘及陈列物按第 52 帧不计玻璃折射的几何投影选取，包含抓手和托片。固定矩形另列，限本机位和本次显示变换。H 的局部复拍不含纸袋。灰度至少 160 用来比较亮点分布，不能替代判断画面重心。',测区=zones,灯光控制=q['控制'],实测=res)
        rec(EV/'cabinet_score.json',data)
if __name__=='__main__':check(sys.argv[1:])