"""从原始图中显示同一个矩形，切换玻璃、法线和试装条件，不生成润饰图。"""
from elements import *
from PIL import Image
def optics():
    data=read(EV/'optic_check.json')['机位']
    specs={'G':[0,571,512,288],'H':[281,266,736,414],'B':[267,608,384,216],'D':[764,340,656,369]}
    names={'Mounted':'初版装配','Ward':'只修柜罩法线与切线','Fitted':'试装包 · 实体玻璃','Glazed':'试装包 · 薄板材质'}
    choices=[]
    for angle,(left,top,w,h)in specs.items():
        d=data[angle]
        assert w*9==h*16
        for x,y in d['双眼投影']:assert left<x<left+w and top<y<top+h
        cards=[]
        for j,(name,file,digest)in enumerate(zip(d['图组'],d['文件'],d['摘要'])):
            assert sha(EV/file)==digest
            with Image.open(EV/file)as q:assert q.size==(1920,1080)
            stat=d['测量']['头部框内店员']
            mean=stat['显示均值'][j]if stat['像素']else None
            cards.append([name,file,names[name],mean])
        choices.append(dict(view=angle,maps=cards,css=[1920/w*100,-left/w*100,-top/h*100],size=[w,h]))
    markup="""<style>
    #visor{padding:16px clamp(10px,2vw,23px);background:#132f35;color:#eef3ed;margin:20px 0;border-radius:6px}
    #visor h3{font-size:21px;line-height:1.55;font-weight:500}#visor p{font-size:14px;color:#bad5ce;margin:12px 0 0}
    #visor .peek{position:relative;overflow:hidden;display:block;aspect-ratio:16/9;border-radius:3px;outline:1px solid #486364}
    #visor .peek img{position:absolute;max-width:none;display:block;height:auto}
    #visor .cases{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 12px}
    #visor .cases b{display:block;color:#e2d2a8;font-weight:500;font-size:15px;line-height:1.6;margin-bottom:5px}
    #visor button{color:#d9ebe4;background:#1c4046;border-color:#597974}#visor button[aria-pressed=true]{background:#ffce86;color:#203636}
    @media(max-width:650px){#visor .cases{grid-template-columns:1fr}}
    </style>
    <div id="visor"><h3>从柜罩边缘看过去</h3>
    <div class="controls"><button data-look="0">G　看脸</button><button data-look="1">H　看层板</button><button data-look="2">B　入口</button><button data-look="3">D　正面</button></div>
    <div class="cases"></div><p id="viewsize"></p><p>图下读数沿用每个机位的一处固定区域，取头部包围框内标签为店员的像素，计算 0 到 255 的显示亮度均值。里面可能有头发、衣领或折射错位，不能当成看清五官的证明。</p></div>"""
    js="""const root=document.getElementById('visor')
    const buttons=root.querySelectorAll('button')
    function render(n){
     const row=views[n], box=root.querySelector('.cases')
     box.replaceChildren()
     row.maps.forEach(([key,url,name,mean])=>{
      const wrap=document.createElement('div')
      const label=document.createElement('b')
      label.textContent=name
      const a=document.createElement('a')
      a.href=url;a.className='peek';a.target='_blank';a.rel='noopener'
      const image=document.createElement('img')
      image.alt=row.view+'　'+name+'　打开整图'
      image.src=url
      image.style.width=row.css[0]+'%'
      image.style.left=row.css[1]+'%'
      image.style.top=row.css[2]+'%'
      const p=document.createElement('p')
      p.textContent='头部框内均值 '+(mean===null?'无样本':mean.toFixed(1))+'　·　点击图像看全幅 ↗'
      a.appendChild(image)
      wrap.append(label,a,p)
      box.appendChild(wrap)
     })
     root.querySelector('#viewsize').textContent=row.view+'　/　从 1920 × 1080 原图显示相同的 '+row.size.join(' × ')+' 像素区域。'+(row.maps.length===4?'先单独改法线与切线，再改浪片边沿，最后改玻璃。':'第一幅至第二幅包含柜罩法线和水片接边两项变更。最后两幅只换柜罩材质。')
     buttons.forEach(b=>b.setAttribute('aria-pressed',+b.dataset.look===n))
    }
    buttons.forEach(b=>b.onclick=()=>render(+b.dataset.look))
    render(0)"""
    return markup+'<script>{const views='+json.dumps(choices,ensure_ascii=False,separators=(',',':'))+';'+js+'}</script>'
