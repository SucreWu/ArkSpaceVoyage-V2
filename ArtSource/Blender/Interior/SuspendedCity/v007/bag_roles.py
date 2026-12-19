"""从逐物体射线结果分出袖子、手和背包，核对初测中每个可见像素和遮挡总数。"""
from parcel_report import *
labels=['空','袋体可见','店员捏口手','顾客托底手','顾客扶侧手','上衣和纽扣','托底侧衣袖','扶侧前臂与衣袖','背包和肩带']
palette=['#0b252c','#ffc978','#cba9ff','#6ffff0','#ff8f7a','#b6bdbc','#368fcf','#c86285','#91bd63']
pack=('Pack','Lid','Gusset','Patch','Harness','Hook','Webbing','Loop','Badge')
def slot(name):
    plain=name.split('.')[0]
    if plain=='Base_Sleeve':return 6
    if plain in ('Side_Forearm','Side_Sleeve','Side_Cuff','Side_Raglan','Side_Monitor'):return 7
    if plain in ('Guest_Button','Guest_Shirt'):return 5
    if plain.startswith('Guest_')and plain[6:].startswith(pack):return 8
    for prefix,j in [('Pinch_',2),('Base_',3),('Side_',4)]:
        if plain.startswith(prefix):
            assert plain[len(prefix):].startswith(('Palm','Thumb','F')),name
            return j
    raise ValueError('请核实遮挡物 '+name)
def compute():
    objs=read('BagObjects')
    earlier=read('BagWalk')
    report=read('bag_report')
    assert objs['旧版分类']==report['复核依据']==sha(EV/'BagWalk.json')
    assert objs['脚本']==sha(SRC/'parcel_layers.py')and objs['逐像素依据']==sha(SRC/'parcel.py')
    assert objs['来源']==earlier['来源']
    table={int(k):row for k,row in objs['对应物件'].items()}
    table[1]=dict(物体='Parcel',旧类=1,新类=1)
    for k,item in table.items():
        if k!=1:item['新类']=slot(item['物体'])
    def redo(frame,original):
        groups=Counter()
        sizes=Counter()
        new=[]
        old=[]
        for y,runs in frame['行段']:
            q=[]
            v=[]
            for a,b,idx in runs:
                r=table[idx]
                groups[r['新类']]+=b-a
                if idx>1:sizes[r['物体']]+=b-a
                for line,code in [(q,r['新类']),(v,r['旧类'])]:
                    if line and line[-1][2]==code and line[-1][1]==a:line[-1][1]=b
                    else:line.append([a,b,code])
            new.append([y,q])
            old.append([y,v])
        assert old==original['行段'] and sizes==Counter(dict(original['遮挡物']))
        assert frame['遮挡物']==original['遮挡物']and frame['帧']==original['帧']
        assert groups[1]==frame['实际可见']==original['实际可见']
        assert sum(groups.values())==frame['单独入画']==original['单独入画']
        record={**frame,'行段':new}
        return record,[groups[j]for j in range(1,len(labels))]
    frames=[]
    assert len(objs['逐帧'])==len(earlier['逐帧'])==len(report['逐帧'])==288
    for measured,prior,row in zip(objs['逐帧'],earlier['逐帧'],report['逐帧']):
        v,hist=redo(measured,prior)
        assert row['帧']==v['帧'] and hist[0]==row['类别计数'][0]
        frames.append(v)
        row['类别计数']=hist
        if v['帧']in [52,100,112,154,175,185]:print('分开衣袖与手',v['帧'],hist,flush=True)
    high,counts=redo(objs['复核']['G'],earlier['复核']['G'])
    assert counts[0]==1421 and sum(counts)==1795
    masks=dict(物体记录=sha(EV/'BagObjects.json'),逐帧=frames,复核=dict(G=high),分类=labels)
    path=EV/'BagLayers.json'
    if path.exists():assert read('BagLayers')==masks
    else:
        with path.open('x',encoding='utf8')as file:json.dump(masks,file,ensure_ascii=False,separators=(',',':'))
    report.update(分类=labels,类别=labels[1:],颜色=palette,投影记录=sha(path),逐物体记录=sha(EV/'BagObjects.json'),初测说明=sha(EV/'bag_report.json'),高分辨率对照G=counts,物体分组=table,说明='帧段含首尾。完全遮挡仅统计袋面本来有投影而被挡住的时刻。画外不计被挡，分母仅取入画部分。初测把袖子同上衣背包归为顾客其余，文字却将它们列在手上。本表逐物重算，手只计掌和指。另分出托底侧袖子，扶侧的前臂、袖子及腕部，上衣和纽扣，背包和肩带。每一段折回原分组后，所有像素、物体遮挡计数和可见帧段均与初测一致。单样本不代表肉眼可辨。')
    report['物体分组']={str(k):v for k,v in table.items()}
    if (EV/'bag_roles.json').exists():assert read('bag_roles')==report
    else:
        with (EV/'bag_roles.json').open('x',encoding='utf8')as file:json.dump(report,file,ensure_ascii=False,indent=2)
if __name__=='__main__':compute()
