"""说明托盘几何、法线和成组试装的三次区别，所有图片来自原始渲染。"""
from counter_detail import *
def shelf_notes(art,pack):
    geometry=read(EV/'ShelfMask.json')
    trial=read(EV/'ShelfScore.json')
    complete=read(EV/'ShelfVerify.json')
    assert complete['按归档核对数']==24 and complete['亭组三角面']==19988
    assert trial['备选']=='Matte'and geometry['几何相同']
    s=note('<strong>为什么不直接用 19,916 面这一版</strong>　压缩后的圆包变成了上下两个角锥。D 正看时中央有明显的折线，H 斜看时数个面包连成锯齿。原版和试装包都留下，另用两种中级盘做同位复拍。')
    options=[]
    for k,title in (('H','斜看'),('D','正看'),('G','走近'),('B','入口')):
        def one(tag,label,body):
            return ['ShelfTrial/'+tag+'_'+k+'.png',k+'　/　局部复拍',label,body]
        options.append([title+' · 截面',one('Mixed','三道七边环','中部折角突出。每只 38 个三角面。'),one('Crust','四道六边环','保持外包围和落点。每只加 6 面，外形更圆，亮暗交界仍然锯齿化。')])
        options.append([title+' · 法线',one('Crust','沿用原有分面规则','看上排左侧面包，亮部压成向下的三角。'),one('Matte','法线沿剖面平滑过渡','不再改变三角形。亮暗分界变柔，顶端仍有折边。')])
    s+=gallery(options)
    for cam,rect in (('D',(486,448,480,240)),('H',(390,358,432,252))):
        row=trial['实测'][cam]['原幅']
        old=row['原中级']
        new=row['新中级']
        assert sha(EV/'MixCups'/(cam+'.png'))==row['初始']
        assert sha(EV/'Display'/(cam+'.png'))==row['选用']
        s+=grid(card('MixCups/'+cam,cam+'　/　原中级组合',f'与首级相比，托盘共同检查区内有 {old["任一通道差超过24"]:,} 个像素至少一个通道相差超过 24。',rect,True),
                card('Display/'+cam,cam+'　/　新中级组合',f'同一区域相差超过 24 的降到 {new["任一通道差超过24"]:,} 个。下层角包和咖啡杯沿用原中级。',rect))
    cells=[]
    for k in 'BGDH':
        q=geometry['镜头'][k]
        cells.append((k+'　轮廓差',f'{q["旧中级"]["轮廓改变量"]:,} → {q["新中级"]["轮廓改变量"]:,} 像素，减少 {100*q["变化减少比例"]:.1f}%。'))
    s+=stats(*cells)
    s+=note('以首级为基准，在 1920 × 1080 原幅上检查六只盘和陈列物。轮廓差计两张几何投影中有且仅有一张覆盖的像素。颜色统计另取三种轮廓的并集，使用 8 位显示色。原中级 B、G 对照保留首级杯组，杯具投影仅 0 和 1 像素。局部复拍和 D、H 原幅的两种中级组合都使用中级杯组。')
    s+=note('<strong>中距离保留 19,988 面的组合</strong>　用原包的中级角包盘和两只杯，另换四只中级圆包与长包盘。16 个亭组实例合计 19 个材质槽，纹理展开估算仍约 98.7 MiB。两份归档分目录读取，按第 52 帧回查全组 24 个实例。近看和交互仍选 SC_Service 的首级。实际换级时机与帧耗待验。')
    s+=links(('中距离试件 ZIP',pack+'SC_D07_Shelf.zip'),('试装说明',pack+'Shelf/README.md'),('独立组合母版',art+'SC_Shelf.blend'),('中级实例表',pack+'Shelf/instances.json'),('原幅对照','ShelfScore.json'),('托盘轮廓','ShelfMask.json'),('重开核对','ShelfVerify.json'),('MCP 回读','mcp_shelf.json'))
    return s
