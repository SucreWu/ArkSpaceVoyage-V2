"""为第 3 至 5 段的 90 秒评审片排版，只画文字和图框。实际视频由 FFmpeg 读取原帧。"""
from tour_build import spec
from elements import *
from playwright.sync_api import sync_playwright
from html import escape
def cuts():
    # 局部的中心与宽度按各自原幅归一化。两栏使用完全相同的范围。
    subjects=[
        ('手指退出纸袋','指尖钻入袋面','松指时向外退出','初版食指在第 62 帧最深穿入约 21.9 毫米。','右图只调整松指方向，保留原掌位和袋口。','台面近检','两图均取第 60 帧。下排放大同一处袋口。',(0.51,0.56,0.592)),
        ('住宅门槛','导轨探出门框','导轨嵌平','往返路线共查出 38 处净空异常。','沿相同路线再查 19,817 个脚位，未见异常。','门框近检','下排看两条轨道与右门柱交界。游戏中的开合和防夹待验。',(0.328,0.815,0.46)),
        ('高台水面','海里多出一块亮斑','消除补光板的镜面反射','右上方的灯板倒影与左侧浪沿争抢视线。','保留建筑受光，让右上方的水腹暗下来。','高台 A','下排放大右上方反光。两图取自布光过程，后面的固定片为最终灯光。',(0.65,0.146,0.49)),
        ('入口斜光','斜光盖住后排窗带','收窄光束覆盖','明亮的光带一直落到远处楼前。','楼顶转折和第二排窗带重新露出。','入口 B','下排看后方退台顶边。此轮只查斜光，未换机位和曝光。',(0.419,0.456,0.41)),
        ('陈列柜罩','弧面把层板扭斜','分开弧面与端盖的法线','左侧亮带把上下两层面包叠到了一起。','同时重算切线，柜罩、托片和灯均未挪动。','斜看 H','下排同一区域可见面包与层板。后续另测薄板透光和陈列灯功率。',(0.301,0.437,0.212)),
        ('主浪接缝','远级侧边漏底','边行对齐半米网格','相邻两块水已对齐，接回母面仍有橙色透出。','此视角露出橙色背景的像素由 10,989 降为 0。','几何诊断','原视宽 1.28 米。下排放大外侧接缝，颜色只用于检查漏底。',(0.48,0.498,0.226))]
    movies,pairs,shots=spec()
    timeline=[]
    for (code,a,b),caps in zip(pairs,subjects):
        tag,l,r,cl,cr,label,note,zoom=caps
        timeline.append(dict(方式='对照',题目=tag,段号=int(code[:2]),秒=4,图源=[v[0]+'.png' for v in (a,b)],标题=[l,r],说明=[cl,cr],标记=label,脚注=note,局部=list(zoom)))
    source={item[0].split('　')[0]:item[1]+'.png' for item in shots}
    def scene(tag,stage,name,lens,lead,points,legend,caption):
        film=name in {item[0] for item in movies}
        seconds=(6 if name in ['TrackH','Palm']else 12)if film else 3
        timeline.append(dict(方式='原速'if film else '定格',秒=seconds,题目=tag,段号=stage,片名=name,图源=['v007/'+name+'/%04d.png'if film else source[name]],机位=lens,题签=lead.split('/'),观察=points.split('/'),标记=legend,脚注=caption))
    scene('出檐到家',4,'WalkIn','B → J','走到/家门','B   入口/G   递袋/D   正看/H   斜看/J    到家','12 秒实走','走过 31.89 米。到 G 时两人正交接，走到顾客身后时整袋被挡约 1.21 秒。')
    scene('住宅转角',4,'J','J','到家/门口','齐平门槛/门后过渡/窗框进深','站在门前','看门套右边的进深和门后空间。这里保留相册位与氧舱接口。')
    scene('斜看交接',4,'TrackH','H','松开/袋口','先抬起/同承重/再松手','固定视角','先看折口上的手放开，再看顾客收回纸袋。扶侧的手被身体挡住。')
    scene('台面近检',4,'Palm','+35mm','托住/袋底','捏住折口/托住底面/扶稳侧面','检查相机','光心高出台面 35 毫米。此处只查手指接触，玩家视角看上一段。')
    scene('仰看近浪',4,'C','C','抬头/看浪','近浪/深色水腹/透光边','原位仰看','入口上方和远处的 W2 卷浪属于同一片连续海面。')
    scene('高台看浪',4,'TrackA','A','登上/高台','左上浪沿/右侧列车/街谷主树','固定视角','左上浪沿向下卷，右上列车向前行驶。出餐窗仍在画面下方。')
    scene('沿栏认窗',4,'LookBack','A → F','低头/认窗','A1  俯看/抬头沿栏/F    侧望/F1  俯看','沿栏实走','先在 A 原地低头，再沿栏杆走 6.32 米到 F，回看同一座早餐亭。')
    scene('侧栏俯看',4,'F1','F1','认出/街角','看树池/看檐口/看出餐台','固定光心','台面、树叶与第二节车窗在 16∶9 实走中仅 6 帧同时露出，20∶9 为 0 帧。')
    scene('回望入口',4,'E','E','回望/来路','返回标记/街道轮廓','回程检查','仍需转向确认返回点。这里保留街道关系，游戏内返回和落点待验。')
    scene('入口试装',5,'B','B','长街/入口','左侧早餐亭/右侧主树/右上列车','第 52 帧','近景换用试装件。车底轴仍被轨顶挡住，远景保留体量。')
    scene('柜台试装',5,'H','H','再看/柜台','左侧陈列/中间交接/右侧出杯','第 52 帧','保留人物，柜灯降至原功率的 8.5%。美术待审，UE 移动预览与真机待验。')
    t=0
    for i,row in enumerate(timeline,1):
        row.update(章节=i,开始秒=t,起帧=t*24+1,止帧=(t+row['秒'])*24)
        t+=row['秒']
    assert t==90 and len(timeline)==17
    return timeline
def html(r):
    pair=r['方式']=='对照'
    number=r['章节']
    place='失败与修正'if pair else '台面近检'if r['片名']=='Palm'else '玩家视角'if r['段号']==4 else '同街试装'
    name={3:'近景样板',4:'用光与运动',5:'最小交换'}[r['段号']]
    label='第 '+str(r['段号'])+' 段　'+name
    s='<header><b>悬海城</b><em>D07</em><span>'+label+'</span><i>Blender　/　'+place+'</i><strong>'+str(number).zfill(2)+' / 17</strong></header>'
    if pair:
        for j,(side,flag)in enumerate([('left','修正前'),('right','修正后')]):
            s+='<div class="compare '+side+'"><div class="title"><i>'+flag+'</i>'+escape(r['标题'][j])+'</div><div class="edge"></div><div class="result">'+escape(r['说明'][j])+'</div></div>'
    else:
        motion=r['方式']=='原速'
        title='检查高度'if r['片名']=='Palm'else '沿街走位'if r['片名']=='WalkIn'else '高台走位'if r['片名']=='LookBack'else '机位'
        camera=r['机位'].replace(' → ','→')
        s+='<aside><div class="type">'+title+'</div><div class="cam">'+camera+'</div><h1>'+'<br>'.join(r['题签'])+'</h1><div class="rule"></div>'
        s+='<div class="route">'+''.join('<div>'+item+'</div>'for item in r['观察'])+'</div>'
        s+='<div class="duration">'+('原速　'+str(r['秒'])+' 秒<span>24 FPS</span>'if motion else '定格<span>16 : 9</span>')+'</div></aside>'
    s+='<footer><b>'+r['标记']+'</b>'+escape(r['脚注'])+'</footer>'
    s+='<div class="mark">'+''.join('<i style="flex:'+str(k['秒'])+'" class="'+('now'if k['章节']==number else 'seen'if k['章节']<number else '')+'"></i>'for k in cuts())+'</div>'
    return (SRC/'reel.html').read_text('utf8').replace('<body></body>','<body class="'+('paired'if pair else 'single')+'">'+s+'</body>')
def plates(dest,rows):
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
        p=b.new_page(offline=True,viewport={'width':1920,'height':1080},device_scale_factor=1)
        for r in rows:
            p.set_content(html(r),wait_until='load')
            p.evaluate('document.fonts.ready')
            bad=p.evaluate("""()=>[...document.querySelectorAll('.result,.title,.route>div,.cam,footer,aside')].filter(e=>e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1).map(e=>[e.tagName,e.className,e.innerText,e.scrollWidth,e.clientWidth])""")
            assert not bad,(r['章节'],bad)
            p.screenshot(path=str(dest/('Plate%02d.png'%r['章节'])))
        b.close()
