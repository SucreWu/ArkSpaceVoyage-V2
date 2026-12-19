"""本地评审页通用排版。保留原幅，点图在新标签页查看原件。"""
from html import escape as e
from pathlib import Path
import json,sys,os
STYLE="""
*{box-sizing:border-box}body{color:#152f34;background:#f3f2eb;margin:0;font:16px/1.72 "Microsoft YaHei UI","Microsoft YaHei",sans-serif;font-weight:400}html{scroll-behavior:smooth}
main{width:min(1440px,94%);margin:auto}header{background:#0b3038;color:#fffefa;border-bottom:5px solid #ba7947}
.banner{width:min(1440px,94%);margin:auto;padding:26px 0 24px;display:flex;gap:28px;align-items:center}.no{font:500 65px/1 Georgia;color:#ffc27f;padding:6px 23px 6px 0;border-right:1px solid #699093}h1,h2,p,h3{margin:0}
h1{font-size:clamp(25px,2.8vw,41px);font-weight:650;letter-spacing:.04em;line-height:1.35}h2{font-size:clamp(21px,2vw,29px);letter-spacing:.03em;line-height:1.47;font-weight:650}h3{font-size:19px}header small{letter-spacing:3px;color:#95c9c5}
.eyebrow{margin-left:auto;text-align:right;color:#bdd4d3;font-size:14px}.intro{font-size:16px;max-width:1080px;color:#395957;margin-top:6px}
nav{display:flex;gap:23px;align-items:center;padding:12px 0;border-bottom:1px solid #c9d4cd;flex-wrap:wrap}a{color:#12696d;text-underline-offset:4px;text-decoration-thickness:1px}nav a{font-weight:650;text-decoration:none}
section{margin:0 0 31px;padding:23px 0 0;border-top:1px solid #bccfcb;scroll-margin-top:10px}#board{border-top:none;margin-bottom:13px;padding-top:19px}
.k{display:inline-block;font:600 16px Consolas,monospace;letter-spacing:1px;margin-right:14px;color:#936034}.grid{display:grid;grid-template-columns:repeat(var(--cols,2),minmax(0,1fr));gap:16px;margin:16px 0}
figure{margin:0;align-self:stretch;background:#fffefa;border:1px solid #d1d9d4;overflow:hidden;border-radius:4px}figure a{display:block;position:relative}
img,video{display:block;width:100%;height:auto;background:#132e32}img{aspect-ratio:16/9;object-fit:contain}figcaption{padding:11px 16px 14px;line-height:1.6;font-size:15px}figcaption b{display:block;font-size:16px;color:#0f464a;margin-bottom:3px}
.tag{display:inline-block;position:absolute;left:11px;top:11px;color:#fff;background:#0c4146ed;font-weight:600;padding:4px 12px;font-size:13px;letter-spacing:.05em}.bad .tag{background:#8d4529ed}.bad b{color:#923f22}
.note{border-left:4px solid #bf7e51;background:#eae5d9;padding:12px 20px;margin:17px 0}p+p{margin-top:7px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#a4c1bc;border:1px solid #a4c1bc;margin-top:20px}.stats div{padding:13px 16px;background:#e5eee8;font-size:14px}.stats b{display:block;color:#125b5f;font-size:16px}
.files{display:flex;flex-wrap:wrap;gap:8px 20px;margin-top:13px}.files a{background:#fffefa;border:1px solid #cedbd1;padding:5px 13px;text-decoration:none}.files a:hover,button:hover{background:#cce1da}
.controls{display:flex;gap:6px;flex-wrap:wrap;margin:16px 0 12px}button{font:600 14px "Microsoft YaHei";border:1px solid #97aaa3;border-radius:4px;background:#fffefa;color:#15575c;cursor:pointer;padding:9px 15px}button[aria-pressed=true]{background:#12494f;color:#fffefa;border-color:#12494f}
footer{text-align:left;padding:20px 0 54px;color:#567073;border-top:1px solid #bccfcb}details{background:#e7ede6;margin:14px 0;padding:12px 18px}summary{cursor:pointer;color:#125158;font-weight:600}strong{color:#7f451b}
@media(max-width:950px){.stats{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.eyebrow{display:none}}@media(max-width:670px){.banner{gap:13px}.no{font-size:39px;padding-right:11px}.grid,.stats{grid-template-columns:1fr}.intro{font-size:15px}nav{gap:8px 18px}.k{font-size:13px}.tag{font-size:12px;top:6px;left:6px}figcaption{font-size:14px;padding:9px 12px}header small{font-size:11px;letter-spacing:1px}button{font-size:13px;padding:8px 10px}}@media print{body{font-size:11pt}section{break-before:page}#board{break-before:auto}figure,details{break-inside:avoid}.files,nav,button{display:none}}
"""
JS="""document.querySelectorAll('[data-vars]').forEach(s=>{let v=JSON.parse(s.dataset.vars);let keys=s.querySelectorAll('button');function change(k){keys.forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.k===k)));s.querySelectorAll('figure').forEach((fig,j)=>{let [src,tag,title,note]=v[k][j+1];let a=fig.querySelector('a');a.href=src;fig.querySelector('img').src=src;fig.querySelector('img').alt=title;fig.querySelector('.tag').textContent=tag;fig.querySelector('b').textContent=title;fig.querySelector('figcaption span').textContent=note})} keys.forEach((b,k)=>b.addEventListener('click',()=>change(k)));change(0)})"""
def header(n,ver,title,sub,nav):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>D07 · {e(title)} · {ver}</title><style>{STYLE}</style><header id="top"><div class="banner"><div class="no">{n:02}</div><div><small>世代舰漫游　/　层界母舰　/　D07</small><h1>{e(title)}</h1></div><div class="eyebrow">{ver}　·　{e(sub)}<br>米制　/　眼高 1.62 m　/　水平视场 88°</div></div></header><main><nav>""" + ''.join(f'<a href="#{k}">{lab}</a>'for k,lab in nav)+'</nav>'
def fig(url,tag,title,body,bad=False):
    return f'<figure class="{"bad" if bad else "good"}"><a href="{e(url)}" target="_blank" rel="noopener"><img src="{e(url)}" alt="{e(title)}"><span class="tag">{e(tag)}</span></a><figcaption><b>{e(title)}</b><span>{e(body)}</span></figcaption></figure>'
def png(path,tag,title,body,bad=False):return fig(path+'.png',tag,title,body,bad)
def grid(*elements,n=2):return f'<div class="grid" style="--cols:{n}">'+''.join(elements)+'</div>'
def sec(id,num,title,intro=''):
    return f'<section id="{id}"><h2><span class="k">{num}</span>{e(title)}</h2><p class="intro">{e(intro)}</p>'
def note(txt):return '<p class="note">'+txt+'</p>'
def stats(*rows):return '<div class="stats">'+''.join(f'<div><b>{e(a)}</b>{e(b)}</div>' for a,b in rows)+'</div>'
def links(*pairs):return '<div class="files">'+''.join(f'<a href="{e(url)}" target="_blank" rel="noopener">{e(name)}</a>' for name,url in pairs)+'</div>'
def gallery(rows):
    data=e(json.dumps(rows,ensure_ascii=False))
    buttons=''.join(f'<button type="button" data-k="{i}">{e(row[0])}</button>' for i,row in enumerate(rows))
    return f'<div data-vars="{data}"><div class="controls">{buttons}</div>'+grid(*(fig(*r)for r in rows[0][1:]),n=len(rows[0])-1)+'</div>'
def end(extra):return '</section><footer><a href="#top">回到页首</a>　'+extra+'</footer></main><script>'+JS+'</script></html>'
def save(dest,s):
    with (dest/'review.html').open('w',encoding='utf8') as f:f.write(s)
    print('已生成评审页',dest)
