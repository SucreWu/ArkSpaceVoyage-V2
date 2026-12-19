"""用已测投影解释车底视线余量。页面滑块只查表，不改变几何。"""
from elements import *
def clearance():
    q=read(EV/'sill.json')
    summary=q['车底']['挡片实验']
    info=[]
    for row in q['逐帧']:
        group=[row['分类'][k]for k in ('裙板','转向架')]
        info.append([round(row['车底轴过边Y米'],3),sum(r['实际可见']for r in group),[sum(r)for r in zip(*[r['新增遮挡']for r in group])]])
    assert len(info)==288
    html="""<style>
    .railcheck{margin:16px 0;padding:18px 24px;border:1px solid #bccfcb;border-radius:6px;background:#fffefa}
    .railcheck h3{font-weight:600;font-size:18px}.railcheck .keys{display:flex;gap:13px;flex-wrap:wrap;color:#426467;font-size:14px;margin:8px 0}
    .railcheck .knobs{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:10px 0}
    .railcheck label{font-size:15px;font-weight:600;display:flex;align-items:center;gap:14px}
    .railcheck label b{font:600 16px Consolas,monospace;color:#0e5d60;white-space:nowrap}
    .railcheck input{accent-color:#135e62;min-width:60px;flex:auto}.railcheck p{font-size:14px;color:#335358}
    .railcheck svg{width:100%;display:block;height:164px;cursor:crosshair;touch-action:pan-y}
    .railcheck .stats{margin:12px 0}.railcheck .stats div{background:#f3f3ed}
    .railcheck span{display:inline-flex;align-items:center;gap:6px}
    .railcheck span:before{content:"";display:block;width:16px;height:6px;border-radius:4px;background:#85a5a4}
    .railcheck span+span:before{background:#b87743}
    @media(max-width:700px){.railcheck .knobs{grid-template-columns:1fr}.railcheck{padding:14px}.railcheck svg{height:125px}}
    </style><div class="railcheck"><h3>右侧平台多一段实心遮挡，B 还能看见多少车底</h3>
    <div class="keys"><span>当前可见的车裙、底板及转向架</span><span>增加遮挡后仍能看见的部分</span>　·　按每帧画面中的像素计</div>
    <svg viewBox="0 0 1148 202" preserveAspectRatio="none" role="img" aria-label="车底可见像素随列车前进的变化">
    <path d="M0 1H1148M0 100H1148M0 201H1148" stroke="#d5e2db" stroke-dasharray="4,5"/>
    <path class="original" stroke="#598687" stroke-width="2" fill="#d3e4e1"/>
    <path class="limited" stroke="#b87743" stroke-width="2" fill="#efc69d"/>
    <line class="tick" x1="0" y1="0" x2="0" y2="202" stroke="#153b3d" stroke-width="2"/></svg>
    <div class="knobs"><label>实心挡片高度<input id="wall" type="range" min="0" max="14" step="1" value="11" aria-label="挡片对照高度"><b class="height"></b></label>
    <label>时刻<input id="railframe" type="range" min="1" max="288" step="1" value="52" aria-label="列车所在帧"><b class="frame"></b></label></div>
    <div class="stats"></div><p>令树和街景保持第 52 帧。仅让列车按原曲线运行，假想在 X 22 米、Y 20–42 米、Z 13.5 米以上加一片连续的实物，计算与它相交的原可见车底像素。示意只测视线。真实栏杆、稀疏支柱或行人会有不同的遮挡范围。没有添加物体或改变临边防护。</p></div>"""
    script="""const box=document.querySelector('.railcheck')
    const q=s=>box.querySelector(s)
    const height=q('#wall'),index=q('#railframe')
    function plot(k){
     return 'M0 201 '+values.map((p,j)=>'L'+(4*j)+' '+(201-(p[1]-(k<0?0:p[2][k]))/10.5).toFixed(2)).join(' ')+' L1148 201Z'
    }
    function show(){
     const k=+height.value,i=+index.value-1
     const n=levels[k],a=values[i],t=a[1]-a[2][k]
     q('.limited').setAttribute('d',plot(k))
     q('.tick').setAttribute('transform','translate('+(i*4)+',0)')
     q('.height').textContent=n['高度米'].toFixed(2)+' m'
     q('.frame').textContent=(i+1)+' / 288'
     height.setAttribute('aria-valuetext',q('.height').textContent)
     const row=[['车底轴过 X 22 米处','Y '+a[0].toFixed(2)+' 米'+(a[0]>42?'，超出平台北端':'，位于平台区间')],['当前帧的原可见面积',a[1]+' 像素'],['仍可见的面积',t+' 像素，少 '+a[2][k]],['全程可见面积损失',(n['全程损失占比']*100).toFixed(1)+'%']]
     q('.stats').innerHTML=row.map(([a,b])=>'<div><b>'+a+'</b>'+b+'</div>').join('')
    }
    q('.original').setAttribute('d',plot(-1))
    height.oninput=index.oninput=show
    const svg=q('svg')
    function move(e){const r=svg.getBoundingClientRect();index.value=Math.round(1+287*(e.clientX-r.left)/r.width);show()}
    svg.onpointerdown=e=>{svg.setPointerCapture(e.pointerId);move(e)}
    svg.onpointermove=e=>{if(svg.hasPointerCapture(e.pointerId))move(e)}
    show()"""
    return html+'<script>{const values='+json.dumps(info,separators=(',',':'))+',levels='+json.dumps(summary,separators=(',',':'),ensure_ascii=False)+';'+script+'}</script>'
