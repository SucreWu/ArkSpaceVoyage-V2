"""把两个固定镜头、两段实走和台面诊断与同一帧的实际场景数据对齐。原图和原片均保留独立链接。"""
from pathlib import Path
import json
root=Path(__file__).resolve().parent
def load(ev,n):return json.loads((ev/(n+'.json')).read_text('utf8'))
def clips(ev):
    from parcel_player import view
    inset,parcel_code=view(ev)
    frames=load(ev,'audit')['逐帧']
    assert len(frames)==288
    points=[[s['主浪薄沿位置'][2],s['列车位移米'],s['轿底米'],s['袋体位移'][2],s['袋体位移'][0]]for s in frames]
    route=load(ev,'arrival')['实测']
    assert len(route)==288
    travel=[]
    total=0.
    for r in route:
        total+=r['速度米每秒']/24
        hit=r['袋心首面']
        role='画外' if hit=='画外' else '纸袋'if hit.startswith('Bag_') else '可直视'if hit=='直达'else hit
        travel.append([round(total,4),round(r['速度米每秒'],4),role,r['机位']])
    deck=[]
    distance=0.
    for row in load(ev,'recall')['实测']:
        distance+=row['速度米每秒']/24
        hit=row['袋心首面']
        zone=row['地标取样']['出餐点']['首面']
        deck.append([round(distance,3),round(row['方位及仰角'][1],2),row['机位'],'纸袋' if hit.startswith('Bag_')else hit,'在画内'if zone!='画外' else zone])
    assert len(deck)==288
    def box(name,title,metric,column,keyframes):
        stats=load(ev,name)
        timing=load(ev,'final_play')['视频'][name]['复播']
        fresh=load(ev,'first_play')['视频'][name]['实播']
        n=stats['逐帧摘要通过']
        width=stats['成片']['width']
        height=stats['成片']['height']
        assert timing['ended']and n==stats['原图摘要种类']
        if column==9:series=[r[1]for r in travel]
        elif column==8:series=[r[1]for r in deck]
        elif column==3:series=[1.15+p[column]for p in points[:n]]
        else:series=[p[column]for p in points[:n]]
        unit={9:'米/秒',8:'度'}.get(column,'米')
        lo=min(series);hi=max(series)
        path=' '.join(f'{j*1000/(n-1):.2f},{61-54*(p-lo)/(hi-lo):.2f}'for j,p in enumerate(series))
        buttons=''.join(f'<button data-at="{i}">{i:03}　{note}</button>'for i,note in keyframes)
        return f"""<article class="clip" data-clip="{name}">
        <h3>{title}</h3>
        <video width="{width}" height="{height}" controls playsinline preload="metadata" poster="{name}/0001.png" src="{name}.mp4" aria-label="{title}"></video>
        <div class="panel">
        <div class="bar"><strong class="frame">001</strong><b class="cue"></b><a href="{name}/0001.png" class="raw" target="_blank" rel="noopener">本帧 PNG ↗</a></div>
        <div class="live"></div>
        <div class="plot"><svg viewBox="0 0 1000 68" preserveAspectRatio="none" role="img" aria-label="{metric}"><polyline points="{path}" fill="none" stroke="#78d6cb" stroke-width="2" vector-effect="non-scaling-stroke"/></svg><i class="needle"></i></div>
        <div class="bar light"><span>{metric}</span><span>{lo:.3f} 至 {hi:.3f} {unit}</span></div>
        <div class="scrub"><button class="prev" aria-label="上一帧">−1</button><input type="range" aria-label="指定帧" min="1" max="{n}" step="1" value="1"><button class="next" aria-label="下一帧">+1</button></div>
        <div class="controls">{buttons}</div>{inset if name=='WalkIn'else''}
        <p>{width} × {height}　/　{n} 帧　/　{n//24} 秒　·　<a href="{name}.mp4" target="_blank" rel="noopener">视频原件</a>　<a href="{name}.json" target="_blank" rel="noopener">本机播放记录</a></p>
        <p>Chrome 首次报告丢帧 {stats['实际播放']['droppedFrames']}。离线复播到 {timing['mediaTime']:.2f} 秒，复播报告丢帧 {timing['droppedFrames']}。另从<a href="Offline/{name}.html" target="_blank" rel="noopener">未自动播放的首帧</a>直接起播，Chrome 报告总帧 {fresh['total']}，丢帧 {fresh['dropped']}。文件共 {n} 帧，已按 24 帧每秒逐帧核对。</p>
        </div></article>"""
    a=box('TrackA','A　高台 · 轨道和浪沿','薄沿 L 的世界高度',0,[(1,'单程起点'),(52,'取样'),(63,'检查跳变'),(126,'列车中段'),(238,'梯至高台'),(288,'单程末端')])
    h=box('TrackH','H　柜台 · 双手接袋','纸袋中心高度',3,[(1,'台面'),(28,'递出'),(52,'共担'),(63,'检查跳变'),(68,'放手'),(126,'收回')])
    walk=box('WalkIn','B → G → D → H → J　走到家门的连续检查','沿实际折线的速度',9,[(1,'入口'),(26,'出檐'),(52,'共同承重'),(76,'走近'),(100,'正对'),(101,'袖口挡心'),(112,'整袋被挡'),(132,'背后'),(133,'只露一点'),(137,'袋角露出'),(154,'侧看'),(170,'转向门廊'),(173,'再次遮住'),(179,'露出边缘'),(185,'袋心出画'),(186,'袋角出画'),(207,'转入门廊'),(280,'家门')])
    assert 'id="bagtrial"' in walk
    above=box('LookBack','A → A1 → F → F1　沿同一跨栏杆认回出餐口','相机俯仰角',8,[(1,'高台'),(36,'上下贴边'),(52,'低头 A1'),(76,'再次同框'),(104,'抬头'),(135,'经过栏中'),(166,'侧窗 F'),(225,'低头 F1'),(285,'回到 F')])
    palm=box('Palm','台面近检　手指与袋底 · 非玩家视线','纸袋中心高度',3,[(1,'台面'),(28,'递出'),(52,'共担'),(68,'放手'),(126,'收回')])
    style="""<style>
    .reels.wide{grid-template-columns:1fr;max-width:1280px;margin:18px auto}.reels.wide .plot{height:39px}.reels{display:grid;gap:16px;grid-template-columns:repeat(2,minmax(0,1fr));margin-top:17px}.clip{background:#103038;color:#f4efdf;border-radius:7px;overflow:hidden}.clip h3{padding:13px 18px;font-weight:550}.clip video{aspect-ratio:16/9}.panel{padding:14px 18px 18px;font-size:14px}.panel a{color:#abf0df}.bar,.scrub{display:flex;align-items:center;flex-wrap:wrap;gap:8px 16px;justify-content:space-between}.bar .frame{font:600 21px Consolas,monospace;color:#ffcb86}.plot{position:relative;height:61px;margin:9px 0 3px;background:linear-gradient(92deg,#0e262e,#193e41);border-bottom:1px solid #6b9194}.plot svg{height:100%;width:100%}.needle{position:absolute;top:0;bottom:0;left:0;width:2px;background:#ffca80}.live{margin-top:4px;color:#dcf4eb}.panel .light{font-size:13px;color:#a8c7c6}.scrub{gap:8px;margin:11px 0}.scrub input{accent-color:#f0be7e;min-width:0;flex:auto;cursor:pointer}.panel button{background:transparent;color:#e4f3ed;border:1px solid #487075;padding:5px 10px;font-size:14px}.panel button:hover,.panel button[aria-pressed=true]{background:#c6efdf;color:#102c2b}.panel .controls{margin:10px 0}.clip p{font-size:13px;margin:5px 0;color:#bfddd6}@media(max-width:880px){.reels{grid-template-columns:1fr}}@media(max-width:460px){.panel{padding:12px}.bar{gap:10px}.scrub input{width:48px}}
    </style>"""
    js=parcel_code+(root/'player.js').read_text('utf8')
    return style+'<div class="reels">'+a+h+'</div><div class="reels wide">'+walk+above+palm+'</div><script>const movement='+json.dumps(points,separators=(',',':'))+',walkFrames='+json.dumps(travel,ensure_ascii=False,separators=(',',':'))+',deckFrames='+json.dumps(deck,ensure_ascii=False,separators=(',',':'))+';\n'+js+'</script>'