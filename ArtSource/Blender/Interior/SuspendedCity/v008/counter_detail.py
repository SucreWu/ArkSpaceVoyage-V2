"""在评审页中显示原幅的同一矩形。缩放和裁切只用于浏览，链接始终指向原图。"""
from elements import *
from html import escape
from PIL import Image
sys.path.append(str(SRC.parent/'v006'))
from board import grid,note,stats,links,gallery
def card(key,tag,body,box,fail=False):
    file=key+'.png'
    left,top,w,h=box
    with Image.open(EV/file)as im:assert im.size==(1920,1080)
    assert left>=0 and top>=0 and left+w<=1920 and top+h<=1080
    framed=f'display:block;overflow:hidden;aspect-ratio:{w}/{h}'
    crop=f'position:absolute;width:{1920/w*100:.8f}%;max-width:none;left:{-left/w*100:.8f}%;top:{-top/h*100:.8f}%'
    return f'<figure class="{"bad"if fail else "good"}"><a style="{framed}" href="{file}" target="_blank" rel="noopener"><img style="{crop}" src="{file}" alt="{escape(tag)}"></a><figcaption><b>{escape(tag)}</b><span>{escape(body)}</span></figcaption></figure>'
def lamp_notes():
    info=read(EV/'cabinet_score.json')
    stats_by_cam=info['实测']
    def scores(cam,group):
        row=next(v for v in stats_by_cam[cam]if v['组别']==group)
        assert row['摘要']==sha(EV/group/(cam+'.png'))
        v=row['局部']
        area=v['六只托盘及陈列物']
        return v['上层圆包']['均值'],v.get('袋面',{}).get('均值'),area['均值'],area['灰度至少160']
    g0,g1=[scores('G',t)for t in ('Glazed','Service')]
    h0,h1=[scores('H',t)for t in ('Glazed','Service')]
    assert g0[0]>g0[1] and g1[0]<g1[1] and g1[3]<g0[3]and h1[3]<h0[3]
    block=note('<b>柜面变清之后，面包又抢了视线。</b>　把 G 的 416 × 208 像素区域放在一起看。三盏柜内面灯保持位置、颜色和形状，只将功率同降至 8.5%。没有改纸袋、人物、街道主光、玻璃和曝光。点任一局部可看原图。')
    box=(16,632,416,208)
    block+=grid(card('Glazed/G','G　/　薄板材质，原灯光',f'上层圆包小框均值 {g0[0]:.1f}，纸袋 {g0[1]:.1f}。柜中高亮区域向右延伸到店员脸下。',box,True),
                card('Service/G','G　/　降低柜内光',f'上层圆包小框均值 {g1[0]:.1f}，纸袋 {g1[1]:.1f}。能看见递袋的手，眼周仍有一道反光。',box))
    block+=stats(('G　共 6,578 像素',f'托盘及陈列物中，灰度达到 160 的像素从 {g0[3]:,} 减至 {g1[3]:,}。'),
                 ('H　共 19,738 像素',f'同一口径从 {h0[3]:,} 减至 {h1[3]:,}。'),
                 ('H　上层仍亮',f'圆包小框均值 {h1[0]:.1f}，袋面 {h1[1]:.1f}。局部亮点未完全消除。'),
                 ('读数范围','8 位显示灰度。范围沿用几何投影，不含折射偏移。数值只用于比较此机位。'))
    rows=[]
    for cam in ('G','H'):
        for a,b,tag,left,right in [
            ('DimTrial','SoftTrial','三盏同调','降至 28%','降至 8.5%'),
            ('OffTrial','SoftTrial','和全关对照','柜灯全关','降至 8.5%')]:
            def panel(group,label):
                val=scores(cam,group)
                return [group+'/'+cam+'.png',cam+'　/　局部复拍',label,f'托盘与陈列物均值 {val[2]:.1f}，圆包小框均值 {val[0]:.1f}。']
            rows.append([cam+' · '+tag,panel(a,left),panel(b,right)])
    block+=gallery(rows)
    block+=note('局部复拍固定原始光心和投影比例，只缩小渲染区域。关掉全部柜灯会让下层陷入暗部。另将上层灯单独降至 6%，中层仍然抢眼。局部降噪与全幅有差异，结论以整图为准。')
    block+=links(('原灯光 G','Glazed/G.png'),('柜灯调整 G','Service/G.png'),('柜灯调整 H','Service/H.png'),('只降上层 G','BreadTrial/G.png'),('只降上层 H','BreadTrial/H.png'),('13 盏灯分组','RaysG.json'),('灯具两轴及功率','Kit/service_lights.json'),('试拍和全幅读数','cabinet_score.json'))
    return block
def mix_notes():
    data=read(EV/'MixCompare.json')
    raw=read(EV/'MixCheck.json')['方案']
    assert data['基准']=='Service'
    values=data['复拍']
    block=note('<b>整亭超过两万面，能不能只换盘和杯。</b>　试装件首级整亭为 21,524 个三角面。保留亭体、玻璃、纸袋、人物和陈列光。先只让六只盘及各自陈列物使用 L1，再只把两只杯切到 L1。两步没有增减文件库中的原型。')
    for group,k,a,b,subject,box in [
       ('MixTrays','D','Service','MixTrays','陈列盘',(484,459,480,206)),
       ('MixCups','H','MixTrays','MixCups','杯组',(1438,495,384,216))]:
        row=values[group][k]
        assert sha(EV/a/(k+'.png'))==row['初始'] and sha(EV/b/(k+'.png'))==row['复拍']
        stat=row['轮廓']
        change=row['并集']
        first=f'投影有 {stat["首级像素"]:,} 个可见像素。'
        last=f'轮廓进出 {stat["轮廓改变量"]:,} 个像素。两级并集中有 {change["差值大于24"]:,} 个像素的 RGB 至少一项相差超过 24 级。'
        block+=grid(card(a+'/'+k,k+'　/　'+subject+'用首级',first,box),card(b+'/'+k,k+'　/　'+subject+'改用中级',last,box))
    changes=[]
    for key,title in [('All','全首级'),('Trays','只换托盘'),('Mixed','再换杯组')]:
        item=raw[key]
        changes.append((title,f'{item["合计三角面"]:,} 个三角面，{item["实例材质槽合计"]} 个实例材质槽，图像估计 {item["展开估算含缩略字节"]/1048576:.1f} MiB。'))
    block+=stats(*changes,('行程检查','每种混用方案检查 11,153 个位置。未检出正常接触之外的三角面相交。'))
    block+=note('仅托盘和杯子用中级时可降至 19,916 面。按原型字节去重并以 RGBA8 估算，纹理展开量未降，未测实际帧耗。D 和 H 保留首级。B 看不见杯组，G 的杯组只占 1 个像素，可作为距离切换的候选。交互前须切回首级。在“同机位滑动对照”中可查看原幅。')
    block+=links(('六只盘的全幅 G','MixTrays/G.png'),('六只盘的全幅 H','MixTrays/H.png'),('盘和杯的全幅 H','MixCups/H.png'),('单件动作复核','MixCheck.json'),('分区与遮挡','MixMask.json'),('同幅变化','MixCompare.json'))
    return block
