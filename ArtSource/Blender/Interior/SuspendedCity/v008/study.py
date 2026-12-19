"""从相同检查器另建贴图对照页。在显存对象中重建一条以所选缩略级开头的贴图链。"""
from elements import *
def assemble(name):
    doc=(EV/'viewer.html').read_text('utf8')
    def change(a,b):
        nonlocal doc
        assert doc.count(a)==1,a
        doc=doc.replace(a,b)
    change('悬海城　交换件观察台','悬海城　贴图对照')
    change('悬海城 · 交换件观察台','悬海城 · 贴图对照')
    change('桌面 WebGL 2</span>','<a href="viewer.html">标准观察台</a></span>')
    change('<p id="caption"></p>','''<p id="caption"></p>
    <div class="mipbox"><div><label for="mip">本组贴图边长</label><select id="mip"><option value="0">原尺寸</option><option value="1">二分之一</option><option value="2">四分之一</option><option value="3">八分之一</option></select></div>
    <div><strong id="estimate"></strong><br><small>只估算 RGBA8 全级纹理。包含缩略级，未计载入峰值与驱动开销。切换时保持镜头和网格不变。</small></div></div>''')
    change('</style>','''.mipbox{display:grid;grid-template-columns:145px 1fr;align-items:center;gap:24px;padding:13px 16px;background:#153137;border:1px solid #39585c;border-radius:10px;font-size:14px}.mipbox label{display:block;margin-bottom:5px}.mipbox strong{color:#ffd198}.mipbox small{font-size:12px;line-height:1.55}
    @media(max-width:670px){.mipbox{grid-template-columns:1fr;gap:10px}}
    </style>''')
    change('const state={operation','const state={mip:1,operation')
    change('async function texture(j,view,index){',(SRC/'levels.js').read_text('utf8')+'\nasync function texture(j,view,index){')
    change('sceneTextures.push(t);bind(0,t)','bind(0,t)')
    change('gl.generateMipmap(gl.TEXTURE_2D);bitmap.close();return t','''gl.generateMipmap(gl.TEXTURE_2D)
 const result=smaller(t,bitmap.width,bitmap.height,rgb?gl.SRGB8_ALPHA8:gl.RGBA8,sam,im.name)
 bitmap.close();sceneTextures.push(result);return result''')
    change('const textures=new Map()','budget=[];const textures=new Map()')
    change('forEach(el=>el.disabled=false)','forEach(el=>el.disabled=false);reportSize()')
    change('prev.other!==state.other)await loadScene()','prev.other!==state.other||prev.mip!==state.mip)await loadScene()')
    change('window.audit={state,change,draw,gl,engine,pause,verified,lib}',"""$('mip').onchange=e=>change({mip:Number(e.target.value)}).catch(fail)
window.audit={state,change,draw,gl,engine,pause,verified,lib,budget:()=>budget}""")
    change("a.download='D07_'","a.download='D07_M'+state.mip+'_'")
    with (EV/(name+'.html')).open('x',encoding='utf8')as f:f.write(doc)
if __name__=='__main__':assemble(sys.argv[1])