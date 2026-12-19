"""生成一个本地总览和可离线带走的精简评审包。复用五条原片和原始 PNG，排除无关中间文件。"""
from elements import *
from inventory import fixed
from zipfile import ZipFile,ZIP_STORED,ZipInfo
from html import escape
from PIL import Image
def spec():
    hand=[[1,'台面'],[28,'递出'],[52,'共同承重'],[68,'松手'],[126,'收回']]
    movies=[
        ('WalkIn','走到家门','B → G → D → H → J','从檐影走进长街','沿原路线走 31.89 米。第 52 帧到 G，双方正共同托住纸袋。到 D 时店员已经松手。101 至 184 帧，袖子和背包挡住袋心，其中 29 帧整袋被挡。到 H 时仍露出约 41% 的袋面。',[[1,'街口 B'],[26,'出檐'],[52,'走近 G'],[100,'正看 D'],[112,'整袋被挡'],[137,'袋角露出'],[154,'侧看 H'],[185,'转向街道'],[207,'转入门廊'],[280,'家门 J']]),
        ('TrackH','侧看交接','H　/　固定玩家机位','谁在递，谁在接','看捏住折口的手指离开纸袋，再看顾客把纸袋收到身前。斜看的 H 能看到部分托手，另一只扶侧手被身体挡住。',hand),
        ('Palm','台面近检','检查相机　/　离台 35 毫米','托底的手在哪里','第 52 帧同时检查袋底、侧面四指和折口。第 68 帧店员已经放手。这个低角度用于核对接触，玩家实际高度看上一条。',hand),
        ('TrackA','高台看浪','A　/　固定玩家机位','海和车能同时读到吗','左上看亮沿向下卷，右上看列车向前行驶。地面的光纹随时间变化。列车单程运行，末尾没有在视野内跳回起点。',[[1,'全景'],[52,'浪沿'],[63,'观察亮度'],[126,'列车'],[238,'梯到高台'],[288,'片末']]),
        ('LookBack','低头认窗','A → A1 → A → F → F1 → F','沿栏杆认回早餐亭','先在 A 原位低头，再抬头沿栏走 6.32 米。第 52 帧对齐 A1，第 225 帧对齐 F1。只用视线转动和实际位移，没有拉长焦距。',[[1,'高台 A'],[36,'三点同框'],[52,'低头 A1'],[104,'抬头'],[166,'侧望 F'],[225,'低头 F1'],[285,'回到 F']])]
    compare=[
        ['03　手指',['v006/Touch/Pinch-60','手指往袋里收','第 60 帧近检。初版在第 62 帧的穿入估计达到 21.9 毫米。'],['v006/TouchE/Pinch-60','松开时向外退出','保持袋体大小和掌位，调整松指方向。最终对手与纸袋抽查 136 帧。']],
        ['03　门槛',['v006/Raised/Sill','地面导轨凸起','路线往返累计 38 条净空异常。只换地面分类仍会出错。'],['v006/Door/Sill','饰板和导轨嵌入地坪','按同一容差复查 19,817 个脚位，规定路线上的支撑与净空异常归零。']],
        ['04　水面',['v007/Lit/A','水腹出现第二块亮矩形','右侧补光板映在海里，边界比浪唇更抢眼。'],['v007/Reflection/A','让补光板退出镜面反射','它仍照亮楼群。这里对比的是一次局部调整，最终效果看下栏的 A。']],
        ['04　窗光',['v007/Beam/B','远处窗带被斜光盖住','亮区落在下一段住宅前面，楼层退让读不出来。'],['v007/Shaft/B','缩小光束覆盖','只比较光束变化。此后又分别调整了背景和材料。']],
        ['05　柜罩',['v008/Mounted/H','透明柜里出现斜亮带','上层面包和搁板在弧形端部被扭到一起。'],['v008/Ward/H','修正曲面的法线和切线','原位置与灯光不变。柜罩不再把两层陈列扭成一条斜带。']],
        ['05　浪缝',['v008/RimGap/Before','水片侧边露出橙色底板','两片水彼此对齐，最外一行却没有对齐周围的半米网格。正交视宽 1.28 米。'],['v008/RimGap/After','边行接回半米网格','橙色背景由 10,989 个像素降至 0。与相邻 410 个接点共用局部原点，避免独立求值漂移。']]]
    stills=[
        ['B　入口','v008/Service/B','入口 B　/　第 5 段试装','早餐亭留在左缘，右侧主树与座椅形成第一段停留。中景的窗带向右转，远楼仍为体量。'],
        ['H　斜看','v008/Service/H','斜看 H　/　第 5 段试装','左侧陈列柜、交接开口和右侧咖啡机各有位置。亭体、纸袋与设备来自回读件，人物沿用 v007，柜内三盏灯同步调低。'],
        ['G　走近','v008/Service/G','走近 G　/　第 5 段试装','先找纸袋，再沿店员的手臂看向脸。到两只眼睛的视线穿过弧面和端板，眼部仍有反光。'],
        ['D　正看','v008/Service/D','正看 D　/　第 5 段试装','定格在共同承重时刻。顾客的手臂挡住袋底，侧手和折口仍能认出。'],
        ['台面近检','v007/Support/Support-52','台面近检　/　第 4 段','看顾客平托的手、扶侧手和店员捏口。独立诊断机位。'],
        ['J　住宅','v007/Fixed/J','家门 J　/　第 4 段','看齐平门槛、右侧窗套与三处相册位。门后只到过渡空间。'],
        ['A　观景台','v007/Fixed/A','观景台 A　/　第 4 段','高台看得见街谷、上方列车和主树的一部分。出餐窗在画幅下方。'],
        ['A1　低头','v007/Detail/A1','原地低头 A1　/　第 4 段','保留原光心，俯看同一处早餐亭。固定 A 的出画问题仍需分开判断。'],
        ['F　侧望','v007/Fixed/F','侧望 F　/　第 4 段','靠舷窗暗带认出车体轮廓。轨道和车身要能分开。'],
        ['F1　低头','v007/Detail/F1','栏角低头 F1　/　第 4 段','从另一个高台位置找回交接窗，观察扶手与底座。'],
        ['C　仰视','v007/Fixed/C','抬头 C　/　第 4 段','近浪和远处主浪共用一张连续母面。朝向沿用入口附近的仰视相机。'],
        ['E　回望','v007/Fixed/E','回望 E　/　第 4 段','返回位置仍由亮块提示，尚未做成可用的游戏入口。']]
    return movies,compare,stills
def render(portable,preview):
    items={}
    def file(name):
        path=EV.parent/name
        if not path.exists()and preview:return None
        assert path.is_file(),path
        if path.suffix=='.png':
            with Image.open(path)as img:img.verify()
        loc='Media/'+name if portable else name[5:]if name.startswith('v008/')else '../'+name
        items[loc]=path
        return loc
    films,pairs,shots=spec()
    movies=[]
    for name,title,angle,heading,note,times in films:
        record=EV.parent/'v007'/(name+'.json')
        if not record.is_file()and preview:continue
        clip=read(record)
        assert clip['输入']['帧率']==24 and clip['实际播放']['ended']
        url=file('v007/'+name+'.mp4')
        assert sha(items[url])==clip['成片摘要']
        poster=file('v007/'+name+'/0001.png')
        movies.append(dict(name=title,angle=angle,title=heading,note=note,frames=clip['逐帧摘要通过'],stops=times,poster=poster,url=url,size=str(clip['输入']['宽'])+' × '+str(clip['输入']['高'])))
    for x,y,z in pairs:
        for item in (y,z):item[0]=file(item[0]+'.png')
    for row in shots:row[1]=file(row[1]+'.png')
    shots=[x for x in shots if x[1]]
    if not preview:assert len(movies)==5 and len(shots)==12
    if not movies and preview:
        print('静帧复核',len(items),'件，等待五段视频。')
        return None
    content=dict(movies=movies,stills=shots,compare=pairs)
    links=[('90 秒评审片','SC_D07_Reel.mp4'),('第 3 段 · 近景','../v006/review.html'),('第 4 段 · 运动','../v007/review.html'),('第 5 段 · 交换','review.html'),('试装件与三维观察台','Kit/review.html'),('高台双画幅逐帧检查','deck.html'),('离线评审包','SC_D07_Review.zip'),('施工手册 2.4','../../../../docs/art/母舰内部/悬海城/新版/00-悬海城制作手册.html')]
    if portable:links=[('文件校验与出处','Index.json')]
    h=(SRC/'tour.html').read_text('utf8')
    nav=''.join(f'<a href="{escape(url)}">{escape(name)} ↗</a>'for name,url in links)
    html=h.replace('@@LINKS@@',nav).replace('@@DATA@@',json.dumps(content,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    if not portable:html=html.replace('<div class="switch">','<div class="switch"><a href="SC_D07_Reel.mp4" style="color:#ffcf91">90 秒评审片 ↗</a>',1)
    return html,items
def build():
    if 'preview'in sys.argv:
        render(False,True)
        return
    html,paths=render(False,False)
    main=EV/'tour.html'
    if main.is_file():assert main.read_text('utf8')==html
    else:
        with main.open('x',encoding='utf8',newline='\n')as f:f.write(html)
    ready,assets=render(True,False)
    output=EV/'SC_D07_Review.zip'
    files=[dict(文件=name,来源=path.relative_to(ROOT).as_posix(),字节=path.stat().st_size,SHA256=sha(path))for name,path in sorted(assets.items())]
    assert len(files)==len(paths) and set(assets.values())==set(paths.values())
    index=dict(用途='悬海城 D07 样板精简评审。解压后打开 index.html。仅供本项目内部评审。',来源='工程 v006 至 v008 的 Blender 渲染及其 24 帧每秒原始编码，无概念图或合成帧。',范围='近景、同街用光与运动、最小交换。UE 移动预览和安卓真机待验。',文件=files)
    members={'index.html':ready.encode('utf8'),'Index.json':json.dumps(index,ensure_ascii=False,indent=2).encode('utf8')}
    if not output.exists():
        with ZipFile(output,'x')as z:
            for key in list(members)+sorted(assets):
                value=members[key]if key in members else assets[key].read_bytes()
                z.writestr(ZipInfo(key,(2026,12,15,0,0,0)),value,compress_type=ZIP_STORED)
    with ZipFile(output)as z:
        assert z.testzip()is None and len(z.infolist())==len(files)+2 and all(v.filename.isascii()for v in z.infolist())
        assert all(z.read(k)==v for k,v in members.items())
        for rec0 in files:assert hashlib.sha256(z.read(rec0['文件'])).hexdigest()==rec0['SHA256']
    report=dict(工程页面=sha(main),归档=sha(output),字节=output.stat().st_size,文件数=len(files)+2,多媒体数=len(files),校验=files)
    fixed(EV/'tour.json',report)
    print('评审页与离线包已核对',report['归档'],report['文件数'],report['字节'])
if __name__=='__main__':build()
