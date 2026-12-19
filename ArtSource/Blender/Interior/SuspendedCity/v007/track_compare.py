"""对照第 63 帧的帧间跳动。图表仅用于定位，左右两张原 PNG 可以逐帧同看。"""
from player import load
from json import dumps
def plot(ev):
    info=load(ev,'track_delta')
    data={angle:{'原片':d['原片']['相邻均差'],'复片':d['复片']['相邻均差']}for angle in ['A','H']for d in [info[angle]]}
    for angle,q in data.items():assert len(q['原片'])==len(q['复片'])==(287 if angle=='A'else 143)
    text="""<style>
    #deltas{margin:14px 0 24px;padding:18px;background:#e0e9e3;border-radius:6px}
    #deltas .panelrow{display:flex;align-items:center;flex-wrap:wrap;justify-content:space-between;gap:12px}
    #deltas svg{display:block;width:100%;height:90px;background:rgba(255,255,255,.6)}
    #deltas img{display:block;max-width:100%;height:auto;aspect-ratio:16/9}
    #deltas b,#deltas a{font-size:15px}#deltas h3{font-size:20px}
    .dual{display:grid;gap:15px;grid-template-columns:repeat(2,minmax(0,1fr))}
    #deltas .old b,#deltas .old a{color:#924522}#deltas .new b,#deltas .new a{color:#0c6764}
    #deltas input{display:block;width:100%;accent-color:#186765;cursor:pointer;margin:12px 0 16px}
    #deltas p{font-size:14px;margin:7px 0}#deltas .pair{display:block;margin:10px 0}
    @media(max-width:660px){#deltas{padding:10px}.dual{grid-template-columns:1fr}}
    </style>
    <div id="deltas">
    <div class="panelrow"><h3>两次渲染的帧间亮度变化</h3><div class="controls"><button data-eye="A">A 高台</button><button data-eye="H">H 取袋</button></div></div>
    <p>帧间差按 0 到 255 的显示灰度计算，每个点取本帧与上一帧的全图平均绝对差。两条线纵轴共用零点。数字下降只能提示在哪段复看。</p>
    <div class="panelrow"><b class="extent"></b><span class="reading"></span></div>
    <svg role="img" aria-label="初片和复拍的帧间平均绝对差" viewBox="0 0 1000 100" preserveAspectRatio="none">
    <polyline fill="none" stroke="#b45325" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <polyline fill="none" stroke="#137777" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <line y1="0" y2="100" stroke="#101f28" stroke-width="1.2" vector-effect="non-scaling-stroke"/>
    </svg>
    <input type="range" min="2" max="288" value="63" aria-label="复查帧">
    <div class="controls"><button data-delta="62">第 62 帧</button><button data-delta="63">第 63 帧</button><button data-delta="64">第 64 帧</button><button data-delta="114">第 114 帧</button><button data-delta="0">复拍最高值</button></div>
    <div class="dual">
    <div class="old"><b></b><a class="pair" target="_blank" rel="noopener"><img alt="初片原帧"></a><a class="videoLink" target="_blank" rel="noopener">初片视频 ↗</a></div>
    <div class="new"><b></b><a class="pair" target="_blank" rel="noopener"><img alt="复拍原帧"></a><a class="videoLink" target="_blank" rel="noopener">复拍视频 ↗</a></div>
    </div></div>"""
    js="""const panel=document.querySelector('#deltas'),at=s=>panel.querySelector(s),all=s=>[...panel.querySelectorAll(s)]
    const slider=at('input')
    let key='A'
    function view(n){
     const row=table[key],size=row.原片.length
     slider.max=size+1
     if(!n)n=row.复片.indexOf(Math.max(...row.复片))+2
     n=Math.min(n,size+1)
     slider.value=n
     const x=1000*(n-2)/(size-1)
     at('line').setAttribute('x1',x)
     at('line').setAttribute('x2',x)
     at('.reading').textContent='帧 '+(n-1)+' → '+n+'　/　'+(size+1)
     for(const [i,c]of ['.old','.new'].entries()){
      const series=i?row.复片:row.原片
      const name=(key==='A'?['Ascent','TrackA']:['HandOver','TrackH'])[i]
      const png=name+'/'+String(n).padStart(4,'0')+'.png'
      at(c+' b').textContent=(i?'复拍　':'初片　')+series[n-2].toFixed(3)
      at(c+' img').src=png
      at(c+' a.pair').href=png
      at(c+' a.videoLink').href=name+'.mp4'
     }
     all('[data-delta]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.delta===n))
    }
    function pick(angle){
     key=angle
     const q=table[key]
     const max=Math.ceil(Math.max(...q.原片,...q.复片)*10)/10
     at('.extent').textContent='纵轴　0 至 '+max.toFixed(1)
     for(const [i,v]of [q.原片,q.复片].entries()){
      all('polyline')[i].setAttribute('points',v.map((t,j)=>[1000*j/(v.length-1),100-100*t/max].join(',')).join(' '))
     }
     all('[data-eye]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.eye===key))
     view(+slider.value)
    }
    all('[data-eye]').forEach(b=>b.onclick=()=>pick(b.dataset.eye))
    all('[data-delta]').forEach(b=>b.onclick=()=>view(+b.dataset.delta))
    slider.oninput=()=>view(+slider.value)
    pick('A')"""
    return text+'<script>{const table='+dumps(data,ensure_ascii=False,separators=(',',':'))+';'+js+'}</script>'
