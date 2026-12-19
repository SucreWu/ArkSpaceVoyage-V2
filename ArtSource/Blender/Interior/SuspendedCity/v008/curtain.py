"""同镜头按比例叠放整幅原图。滑杆只改变可见区域，不重采样或写回原图。"""
from elements import *
from html import escape as esc
from PIL import Image
def curtain():
    shots=[]
    labels={'A':'高台','B':'入口','G':'走近','D':'正面','H':'斜侧','J':'入户','F':'侧窗','C':'仰视','E':'回望','A1':'高台低头','F1':'栏角俯看'}
    for k in ['B','G','H','D','J','A','F','C','E','A1','F1','AWide','BWide','GWide']:
        wide=k.endswith('Wide')
        angle=k[0]if wide else k
        folder='Wide'if wide else 'Detail'if len(k)>1 else 'Fixed'
        src='../v007/'+folder+'/'+angle+'.png'
        raw=('Wide'if wide else 'Detail'if len(k)>1 else 'Rebuilt')+'/'+angle+'.png'
        done=('ReadyWide'if wide else 'ReadyDetail'if len(k)>1 else 'Ready')+'/'+angle+'.png'
        options=[]
        def pair(label,f,x,s,y):
            for link in [x,y]:
                assert (EV/link).is_file(),link
            with Image.open(EV/x)as l, Image.open(EV/y)as r:
                assert l.size==r.size,(label,l.size,r.size)
                assert l.width*9==l.height*(20 if wide else 16)
                options.append([label,f,x,s,y,l.width,l.height])
        if k in ('B','G','H','D'):
            pic='Mounted/'+k+'.png'
            kit='Fitted/'+k+'.png'
            glazed='Glazed/'+k+'.png'
            service='Service/'+k+'.png'
            trays='MixTrays/'+k+'.png'
            pair('精模与推荐装配 · 综合','精模',src,'试装',service)
            pair('只调陈列架三盏灯','原强度',glazed,'降至 8.5%',service)
            pair('只换六只陈列盘','首级',service,'盘用 L1',trays)
            if k in ('H','D'):
                pair('再换两只杯子','盘用 L1',trays,'杯也用 L1','MixCups/'+k+'.png')
                pair('只换中级面包和法线','原中级','MixCups/'+k+'.png','四环中级','Display/'+k+'.png')
            pair('全首级与中距离组合','全首级',service,'新盘和中级杯','Display/'+k+'.png')
            pair('精模与试装 · 原灯光','精模',src,'试装',glazed)
            if k in ('H','G'):
                ward='Ward/'+k+'.png'
                pair('只修柜罩法线与切线','嵌平',pic,'修法线',ward)
                pair('只修主浪两片外沿','修法线',ward,'再接浪',kit)
            pair('只换亭体玻璃材质','实体折射',kit,'薄板',glazed)
            pair('精模与嵌平后的装配','精模',src,'装配',pic)
            pair('只改变柜底安装口','原位',done,'嵌平',pic)
        if (EV/done).is_file():pair('精模与材质适配','精模',src,'适配',done)
        pair('精模与直接回读','精模',src,'回读',raw)
        coat='Coat/'+k+'.png'
        leaf='Backlit/'+k+'.png'
        if (EV/coat).exists():pair('单独换回玻璃','回读',raw,'换玻璃',coat)
        if (EV/leaf).exists():
            pair('单独换叶背','换玻璃',coat,'叶背透光',leaf)
            pair('单独补灯罩','叶背透光',leaf,'灯罩适配',done)
        if (EV/done).is_file():pair('回读与最终适配','回读',raw,'适配',done)
        objects={'Tree':('主树与树池','B','A'),'Kiosk':('早餐亭','B','G','H'),'Home':('住宅','J'),'Guard':('护栏','A','F1')}
        for group,(name,*views)in objects.items():
            if k not in views:continue
            for lod in (1,2):
                alt='Steps/'+k+'_'+group+'_'+str(lod)+'.png'
                pair('仅换'+name+' · L0 与 L'+str(lod),'L0',done,'L'+str(lod),alt)
        if k in ('B','A'):
            for a,b in zip(('00','10','20','21','11','01','02','12'),('10','20','21','11','01','02','12','22')):
                pair('水片换级 · '+a+' 与 '+b,'近'+a[0]+'远'+a[1],'Ridge/'+k+'_'+a+'.png','近'+b[0]+'远'+b[1],'Ridge/'+k+'_'+b+'.png')
        if k!='E':pair('同位分类图','精模投影','Framing_Check/Source_'+k+'.png','回读投影','Framing_Check/Exchange_'+k+'.png')
        shots.append({'label':angle+'　'+labels[angle]+('　20∶9'if wide else ''),'wide':wide,'pairs':options})
    panel="""<style>
    .curtain{background:#0b3137;color:#e0f0e9;padding:14px;border-radius:6px;margin:17px 0}
    .curtain .links,.choose,.rangebar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
    .curtain select{color:#ecf9ef;background:#20434a;border:1px solid #66847d;border-radius:4px;font:15px "Microsoft YaHei UI";padding:7px 20px 7px 10px;max-width:100%}
    .curtain .choose{justify-content:flex-start}.curtain .choose span{font-size:14px;color:#aecbc6;margin-left:auto}
    .curtain .wipe{position:relative;aspect-ratio:16/9;width:100%;cursor:ew-resize;margin-top:12px;overflow:hidden;touch-action:pan-y;user-select:none}
    .wipe img{display:block;position:absolute;inset:0;width:100%;height:100%;object-fit:contain;pointer-events:none}
    .wipe .left{clip-path:inset(0 calc(100% - var(--split)) 0 0)}
    .wipe i{position:absolute;left:var(--split);top:0;bottom:0;width:2px;transform:translateX(-1px);background:rgba(255,236,184,.9);box-shadow:0 0 4px #252115}
    .wipe i:after{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);content:'↔';padding:1px 8px;font:bold 22px Arial;color:#15383b;border-radius:17px;background:#ffdda0;border:1px solid #715b35}
    .rangebar{margin:11px 0 2px;gap:13px}.rangebar input{min-width:10px;flex:1;accent-color:#efc48f;cursor:ew-resize}.rangebar a{font-weight:600;color:#f8d6a2;font-size:15px}
    .curtain p{font-size:14px;color:#b1cfc9;margin:10px 0 0}
    @media(max-width:720px){.curtain{padding:10px}.curtain .choose span{margin:0}.curtain select{font-size:14px}.rangebar{gap:5px}.rangebar a{font-size:13px}}
    </style>
    <div class="curtain" id="wipebox">
    <div class="choose"><select id="still" aria-label="对拍机位"></select><select id="version" aria-label="对照实验"></select><span id="sourceSize"></span></div>
    <div class="wipe" style="--split:51%"><img class="right" alt="右图"><img class="left" alt="左图"><i></i></div>
    <div class="rangebar"><a id="leftLink" target="_blank" rel="noopener"></a><input type="range" min="0" max="100" value="51" aria-label="两图分界线"><a id="rightLink" target="_blank" rel="noopener"></a></div>
    <p id="wipeNote"></p>
    </div>"""
    return panel+'<script>{const compares='+json.dumps(shots,ensure_ascii=False,separators=(',',':'))+';\n'+(SRC/'curtain.js').read_text('utf8')+'\n}</script>'
def pathstrip():
    rows=read(EV/'angle.json')['采样']
    metrics=['纸袋','捏口','托底','扶侧']
    inks=['#a76820','#ae4b39','#16715e','#7d5890']
    chart='<div class="pathread"><h3>站在这条线上，能同时看见哪几只手</h3><div class="bandmap">'
    for j,key in enumerate(metrics):
        chart+='<div class="barline"><b>'+key+'</b>'
        for i,r in enumerate(rows):
            num=r['Exchange']['可见像素'][j]
            # 填色只表示有无，不拿四种面积直接作同一量纲的高低比较。
            chart+=f'<span style="background:{inks[j] if num else "#d7dfdd"}" title="{r["id"]}　{num} 像素"></span>'
        chart+='</div>'
    chart+='</div><label for="station">沿线取样　<span id="location"></span></label><input id="station" type="range" min="0" max="40" step="1" value="8"><div class="controls">'
    for label,i in [('B',0),('出檐',4),('G',8),('转头',16),('D',24),('背后',31),('H',40)]:
        chart+=f'<button data-stop="{i}">{label}</button>'
    chart+='</div><div id="hands" class="stats"></div><p>四行分别表示试件重组后可见的纸袋、捏口、托底和扶侧。彩格表示至少有一个可见像素，灰格表示零。每格是一次站位取样，格宽不代表时间或距离。读数为精模 → 重组。</p></div>'
    style="""<style>.pathread{margin:19px 0;border-top:1px solid #c1d6cf;padding-top:16px}.bandmap{display:grid;gap:4px;margin:14px 0}.barline{display:grid;grid-template-columns:55px repeat(41,minmax(0,1fr));gap:2px;font-size:14px}.barline b{font-weight:500}.pathread input{width:calc(100% - 55px);display:block;margin:13px 0 5px 55px;accent-color:#126466}.pathread .stats b{font-size:14px}.pathread p{color:#365b5c;font-size:14px;margin-top:8px}
    @media(max-width:560px){.barline{gap:1px}.pathread input{width:calc(100% - 46px);margin-left:46px}.pathread .stats{grid-template-columns:repeat(2,1fr)}} </style>"""
    data=[[r['id'],round(r['沿路米'],2),r['Source']['可见像素'],r['Exchange']['可见像素']]for r in rows]
    script="""const slider=document.getElementById('station')
    const stops=Array.from(document.querySelectorAll('[data-stop]'))
    function station(n){
      slider.value=n
      let [name,m,a,b]=info[n]
      document.getElementById('location').textContent=name+'　·　距入口 '+m.toFixed(2)+' 米'
      document.getElementById('hands').innerHTML=['纸袋','店员捏口','顾客托底','顾客扶侧'].map((k,i)=>'<div><b>'+k+'</b>'+a[i]+' → '+b[i]+' 像素</div>').join('')
      stops.forEach(x=>x.setAttribute('aria-pressed',String(+x.dataset.stop===n)))
      document.querySelectorAll('.barline').forEach(row=>row.querySelectorAll('span').forEach((el,j)=>el.style.outline=j===n?'2px solid #102b31':'none'))
    }
    slider.oninput=()=>station(+slider.value)
    stops.forEach(x=>x.onclick=()=>station(+x.dataset.stop))
    station(8)"""
    return style+chart+'<script>{const info='+json.dumps(data,ensure_ascii=False)+';'+script+'}</script>'
