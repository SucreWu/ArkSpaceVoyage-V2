"""从已打开的白模生成离线走查页。网格只保存在页面中，不生成交换文件。"""
import base64
import gzip
import json
from array import array
from math import hypot
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
DST = HERE.parents[4] / 'Saved' / 'Cabin' / 'SuspendedCity' / HERE.name / 'walk.html'
CFG = json.loads((HERE / 'input.json').read_text('utf-8-sig'))
ORDER = list('BGDHJAFCE')+['A1','F1','R']
LAYERS = (0, 18)


def cut(poly, z, sign):
    """裁到玩家的脚底与头顶之间，保留斜面与竖墙的实际交线。"""
    out = []
    for a,b in zip(poly,poly[1:]+poly[:1]):
        u,v = sign*(a.z-z),sign*(b.z-z)
        if u >= 0:
            out.append(a)
        if (u >= 0) != (v >= 0):
            out.append(a.lerp(b,u/(u-v)))
    return out


def proj(vertices):
    return [[round(v.x,5),round(v.y,5)] for v in vertices]


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def perimeter(tris):
    """从支撑三角形并集提取外缘，跨板时消除共边与分段接缝。"""
    segs = []
    for tri in tris:
        for a,b in zip(tri,tri[1:]+tri[:1]):
            dx,dy = b[0]-a[0],b[1]-a[1]
            size = hypot(dx,dy)
            if size < 1e-5:
                continue
            # 三角形逆时针，法线朝外微移后被其他板遮住的部分是内缝。
            u,v = dy*1e-4/size,-dx*1e-4/size
            p,q = (a[0]+u,a[1]+v),(b[0]+u,b[1]+v)
            spans = [(0.,1.)]
            for other in tris:
                if tri is other:
                    continue
                lo,hi = 0.,1.
                for c,d in zip(other,other[1:]+other[:1]):
                    h0,h1 = cross(c,d,p),cross(c,d,q)
                    if max(h0,h1)<0:
                        lo,hi = 1.,0.
                        break
                    if h0<0:
                        lo = max(lo,-h0/(h1-h0))
                    elif h1<0:
                        hi = min(hi,h0/(h0-h1))
                if lo < hi:
                    spans = [(l,r) for x,y in spans for l,r in ((x,min(lo,y)),(max(hi,x),y)) if r-l>1e-7]
                    if not spans:
                        break
            for l,r in spans:
                if (r-l)*size > .001:
                    segs.append([[a[0]+dx*t,a[1]+dy*t] for t in (l,r)])
    return segs


def layers_for(obj, role, mesh, world, levels):
    """用实际平顶支承面和实体水平投影做两层走查，不把装饰面板当成地面。"""
    verts = [world @ v.co for v in mesh.vertices]
    if not verts:
        return
    zmin,zmax = min(v.z for v in verts),max(v.z for v in verts)
    for index,z in enumerate(LAYERS):
        layer = levels[index]
        foot = 0 if role in ('car','cab') else z
        if zmin > foot+1.8 or zmax < foot-.001:
            continue
        if role in ('floor','car'):
            for tri in mesh.loop_triangles:
                vs = [verts[k] for k in tri.vertices]
                if max(abs(v.z-foot) for v in vs)>.002:
                    continue
                pts = proj(vs)
                area = cross(*pts)
                if abs(area)<1e-8:
                    continue
                if area<0:
                    pts.reverse()
                layer['floor'].append(pts)
                if role != 'car':
                    layer['fixed'].append(pts)
                if role == 'car':
                    layer['car'].append(pts)
        if zmin >= foot+1.8 or zmax <= foot+.001:
            continue
        for tri in mesh.loop_triangles:
            vs = [verts[k] for k in tri.vertices]
            p = cut(cut(vs,foot+.001,1),foot+1.799,-1)
            if len(p)>1:
                layer['block'].append(proj(p))


def encode(data):
    return base64.b64encode(gzip.compress(data,compresslevel=4,mtime=0)).decode('ascii')


def payload():
    # 第 1 帧保留两层门全开，初始停靠层和关门动作由预览控制。
    S = bpy.context.scene
    S.frame_set(1)
    graph = bpy.context.evaluated_depsgraph_get()
    still,moving,panels = array('f'),array('f'),array('f')
    doors = []
    levels = [dict(floor=[],fixed=[],car=[],block=[]) for _ in LAYERS]
    for obj in bpy.context.scene.objects:
        role = obj.get('role','solid')
        if obj.type!='MESH':
            continue
        if obj.name.startswith('Guard_Clear'):
            obj.data.calc_loop_triangles()
            layers_for(obj,role,obj.data,obj.matrix_world,levels)
            continue
        if obj.hide_render or any(c.hide_render for c in obj.users_collection):
            continue
        obj_eval = obj.evaluated_get(graph)
        mesh = obj_eval.data
        mesh.calc_loop_triangles()
        world = obj_eval.matrix_world
        normals = world.to_3x3().inverted_safe().transposed()
        verts = [world @ v.co for v in mesh.vertices]
        colors = [tuple(m.diffuse_color[:3]) if m else (.6,.6,.6) for m in mesh.materials]
        dest = moving if role in ('car','cab') else still
        if role == 'liftDoor':
            dest = panels
            # 从门扇靠轿厢中线的边缘量出闭合行程。
            mid = CFG['候选锚点']['EL_Ground'][1]
            near = min((v.y for v in verts),key=lambda y:abs(mid-y))
            slide = mid-near
            if abs(slide)<.1:
                raise ValueError('请检查第 1 帧层门是否全开')
            doors.append(dict(start=len(panels)//9,count=3*len(mesh.loop_triangles),
                              height=min(LAYERS,key=lambda z:abs(verts[0].z-z)),shift=slide))
        for tri in mesh.loop_triangles:
            rgb = colors[tri.material_index] if colors else (.6,.6,.6)
            for idx in tri.vertices:
                normal = mesh.vertices[idx].normal if tri.use_smooth else tri.normal
                dest.extend(verts[idx])
                dest.extend((normals @ normal).normalized())
                dest.extend(rgb)
        # 走查用同一对象的实体轮廓，倒角不改变支撑标高，避免误判边缘接缝。
        if role!='ignore':
            obj.data.calc_loop_triangles()
            layers_for(obj,role,obj.data,world,levels)
    for layer in levels:
        if not layer['floor'] or not layer['car']:
            raise ValueError('当前文件缺少楼层或轿厢承托面')
        layer['block'].extend(perimeter(layer['floor']))
        layer['edge'] = perimeter(layer['car'])
        layer['emptyEdge'] = perimeter(layer['fixed'])
    cams = {c['id']:c for c in CFG['对照机位']+CFG['补看机位'] if c['id'] in ORDER}
    for code,title in {'A1':'原地俯看交接窗','F1':'从栏角看柜台','R':'回街认窗'}.items():
        cams[code]['title']=title
    info = dict(layers=levels,cams=[cams[k] for k in ORDER],start=len(still)//9,
                cabCount=len(moving)//9,doors=doors)
    return encode((still+moving+panels).tobytes()),encode(json.dumps(info,separators=(',',':'),ensure_ascii=False).encode())


PAGE = r"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'">
<title>悬海城 · D07 v004 白模走查</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#132532;color:#f9f6ea;font:14px/1.4 "Microsoft YaHei",sans-serif;overflow:hidden;user-select:none}
canvas{display:block;width:100vw;height:100dvh;touch-action:none;cursor:grab}
canvas:active{cursor:grabbing}
header,nav,#msg{position:fixed;left:16px;display:flex;align-items:center;gap:7px}
header{top:16px;background:#122832e8;padding:10px 13px;pointer-events:none;border-radius:6px}
header strong{color:#b5e7df;letter-spacing:1px}
small{color:#d9ded8;font-variant-numeric:tabular-nums}
nav{bottom:16px;right:16px;align-items:center;flex-wrap:wrap;pointer-events:none}
button{pointer-events:auto;cursor:pointer;line-height:34px;background:#122832e6;border:1px solid #acbcbc66;min-width:36px;border-radius:5px;padding:0 9px;color:inherit;font:inherit;height:36px}
button:hover,button.active{background:#f5e6c9;color:#132832}
button:focus-visible{outline:2px solid #eabd68}
#help{background:#122832d9;padding:8px 12px;border-radius:5px;font-size:13px}
#msg{bottom:72px;background:#102830ed;padding:10px 14px;border-radius:5px;color:#fbd398;pointer-events:none}
#msg:empty,.clear nav,.clear header{display:none}
#ride{background:#a44a29;border-color:#efc091}
@media(max-width:980px){#help{display:none}nav{gap:3px;bottom:7px;left:7px}button{font-size:12px;min-width:29px;padding:0 6px}header{left:7px;top:7px;font-size:12px}}
</style>
<canvas id="view"></canvas>
<header><strong>D07　v004</strong><span id="shot"></span><small id="pose"></small></header>
<nav><span id="cams"></span><button id="ride">E　乘梯</button><span id="help">拖动转头　WASD 行走　入梯按 E　Z / X 俯看　R 回街　Tab 隐藏</span></nav>
<div id="msg" role="status">正在展开本地白模…</div>
<script>
'use strict';
const $=id=>document.getElementById(id),canvas=$('view'),msg=$('msg');
async function unpack(s){
 const bin=atob(s),arr=new Uint8Array(bin.length);
 for(let i=0;i<bin.length;i++)arr[i]=bin.charCodeAt(i);
 return await new Response(new Blob([arr]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
async function start(){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:true});
 if(!gl)throw Error('当前浏览器未启用 WebGL 2，请在支持图形加速的浏览器打开。');
 const data=JSON.parse(new TextDecoder().decode(await unpack('@DATA@')));
 const geometry=new Float32Array(await unpack('@MESH@'));
 const prog=gl.createProgram();
 function shader(kind,src){
  const s=gl.createShader(kind);gl.shaderSource(s,src);gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error('绘图程序编译失败');
  gl.attachShader(prog,s);
 }
 shader(gl.VERTEX_SHADER,`#version 300 es
 precision highp float;
 layout(location=0) in vec3 position;
 layout(location=1) in vec3 normal;
 layout(location=2) in vec3 color;
 uniform vec3 eye;
 uniform mat3 basis;
 uniform float aspect,up,shift;
 out vec3 n,rgb,toEye;
 void main(){
   // 近面保留正前方 11.5 厘米，远面覆盖整条街。
   const float nearZ=.115,farZ=375.;
   toEye=eye-position-vec3(0.,shift,up);
   vec3 c=-basis*toEye;
   float d=((farZ+nearZ)*c.z-2.*farZ*nearZ)/(farZ-nearZ);
   gl_Position=vec4(1.0355303*c.x,1.0355303*aspect*c.y,d,c.z);
   n=normal;rgb=color;
 }`);
 shader(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec3 n,rgb,toEye;
 uniform vec3 eye;
 out vec4 pixel;
 void main(){
  vec3 v=normalize(n);
  float hemi=.29+.15*v.z;
  float key=max(dot(v,normalize(vec3(.63,-.38,.79))),0.);
  float bounce=max(dot(v,normalize(vec3(-.5,.4,.6))),0.);
  vec3 light=hemi*vec3(.81,.98,1.11)+key*vec3(.75,.69,.56)+bounce*vec3(.14,.27,.31);
  // 海腹朝下，原有顶光照不到。用一盏逆掠光和一盏侧向补光读真实曲率。
  vec3 lit=rgb*light;
  // 低处树冠也使用同一青色，补光只打在 Z 40 米以上的悬海上。
  if(eye.z-toEye.z>35. && rgb.r<.05 && rgb.g>.18 && rgb.b>rgb.g){
   vec3 fill=normalize(vec3(.77,-.48,-.065));
   vec3 side=normalize(vec3(-.28,-.89,-.22));
   float a=max(dot(v,fill),0.);
   float b=max(dot(v,side),0.);
   float underside=smoothstep(.0,.6,-v.z);
   float broad=pow(max(dot(v,normalize(side+normalize(toEye))),0.),9.);
   lit+=rgb*(vec3(.075,.113,.25)*underside+a*vec3(1.35,1.94,1.62)+b*vec3(.50,.94,.91));
   lit+=vec3(.15,.25,.20)*broad;
  }
  // 按相机纵深的对数写入深度，避免远处薄窗与窗洞背面争抢同一深度值。
  gl_FragDepth=clamp(log2(1./(.115*gl_FragCoord.w))/log2(375./.115),0.,1.);
  pixel=vec4(pow(max(lit,vec3(0.)),vec3(.45455)),1.);
 }`);
 gl.linkProgram(prog);
 if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error('无法连接绘图程序');
 gl.useProgram(prog);gl.enable(gl.DEPTH_TEST);
 const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
 gl.bufferData(gl.ARRAY_BUFFER,geometry,gl.STATIC_DRAW);
 for(let i=0;i<3;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,36,i*12)}
 const [eye,basis,aspect,up,shift]=['eye','basis','aspect','up','shift'].map(n=>gl.getUniformLocation(prog,n));
 const rad=Math.PI/180,R=.25,keys=new Set();
 let x,y,z,yaw,pitch,level=0,carZ=0,riding=false,closed=0,current=0,drag=null,dirty=true,since=0;
 function draw(){
  dirty=false;
  const a=yaw*rad,b=pitch*rad,c=Math.cos(a),s=Math.sin(a),t=Math.sin(b),u=Math.cos(b);
  gl.clearColor(.031,.102,.14,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  gl.uniform3f(eye,x,y,z+1.62);
  gl.uniformMatrix3fv(basis,false,[c,-s*t,s*u,-s,-c*t,c*u,0,u,t]);
  gl.uniform1f(aspect,canvas.width/canvas.height);
  gl.uniform1f(shift,0);
  gl.uniform1f(up,0);gl.drawArrays(gl.TRIANGLES,0,data.start);
  gl.uniform1f(up,carZ);gl.drawArrays(gl.TRIANGLES,data.start,data.cabCount);
  gl.uniform1f(up,0);
  for(const door of data.doors){
   gl.uniform1f(shift,door.shift*(door.height===carZ?closed:1));
   gl.drawArrays(gl.TRIANGLES,data.start+data.cabCount+door.start,door.count);
  }
  $('pose').textContent='　'+(riding?'换层中':level?'高台':'街面')+'　'+x.toFixed(2)+' / '+y.toFixed(2)+' / '+z.toFixed(2)+' 米　'+Math.round(yaw)+'° / '+Math.round(pitch)+'°';
 }
 function resize(){
  const scale=Math.min(devicePixelRatio||1,2400/innerWidth,1600/innerHeight);
  canvas.width=Math.round(innerWidth*scale);canvas.height=Math.round(innerHeight*scale);
  gl.viewport(0,0,canvas.width,canvas.height);dirty=true;
 }
 window.addEventListener('resize',resize);resize();
 const key=(i,j)=>i*10000+j;
 for(const zone of data.layers){
  const map=zone.map=new Map();
  for(const poly of zone.block){
   const xs=poly.map(p=>p[0]),ys=poly.map(p=>p[1]);
   for(let i=Math.floor(Math.min(...xs)-R);i<=Math.floor(Math.max(...xs)+R);i++)
    for(let j=Math.floor(Math.min(...ys)-R);j<=Math.floor(Math.max(...ys)+R);j++){
     const id=key(i,j);
     if(!map.has(id))map.set(id,[]);
     map.get(id).push(poly);
    }
  }
 }
 function supported(floor,x,y){
  return floor.some(tri=>tri.every(([i,j],k)=>{
   const [a,b]=tri[(k+1)%3];return (a-i)*(y-j)-(b-j)*(x-i)>=-1e-7;
  }));
 }
 function touches(poly,x,y){
  let inside=false,a=poly[poly.length-1];
  for(const b of poly){
   const u=b[0]-a[0],v=b[1]-a[1],i=x-a[0],j=y-a[1];
   const t=Math.max(0,Math.min(1,(i*u+j*v)/(u*u+v*v||1)));
   if((i-t*u)**2+(j-t*v)**2<R*R-1e-8)return true;
   if((a[1]>y)!=(b[1]>y)&&i<j*u/v)inside=!inside;
   a=b;
  }
  return inside;
 }
 function clear(layer,x,y,parked=carZ){
  // 远景地面仅用于封住视线，本轮只开放 36 米近段。
  if(layer===0&&(y<0||y>36))return false;
  const zone=data.layers[layer],atDoor=parked===layer*18;
  // 空层只承认不动的楼板，并检查整圈脚底离井口的最小距离。
  if(!supported(atDoor?zone.floor:zone.fixed,x,y))return false;
  if(!atDoor&&zone.emptyEdge.some(p=>touches(p,x,y)))return false;
  return !(zone.map.get(key(Math.floor(x),Math.floor(y)))||[]).some(poly=>touches(poly,x,y));
 }
 function car(){
  const zone=data.layers[level];
  return !riding&&carZ===level*18&&supported(zone.car,x,y)&&!zone.edge.some(p=>touches(p,x,y))&&clear(1-level,x,y,18-carZ);
 }
 function note(text){
  msg.textContent=text;since=performance.now()+2600;
 }
 function ride(){
  if(riding)return;
  if(!car()){note(level?'沿平台向左走进轿厢，中心为 X −34、Y 6。':'沿地面箭头向左，在 X −22、Y 6 进入梯厅，走到轿厢中央后按 E。');return}
  keys.clear();riding=performance.now();dirty=true;
  note(level?'返回街面':'升往 18 米高台');
  free();
 }
 $('ride').onclick=ride;
 function free(){
   if(current<0)return;
   $('shot').textContent='自由行走';buttons[current].classList.remove('active');current=-1;
 }
 function jump(i){
  if(riding)return;
  const c=data.cams[i],j=c.foot[2]===18?1:0;
  if(!clear(j,c.foot[0],c.foot[1],c.foot[2])){note(c.id+' 机位净空不足，请复查白模。');return}
  [x,y,z]=c.foot;level=j;carZ=z;closed=0;yaw=c.yaw;pitch=c.pitch;
  current=i;dirty=true;keys.clear();
  $('shot').textContent=c.id+'　'+c.title;
  buttons.forEach((b,n)=>b.classList.toggle('active',n===i));
  note('');
 }
 const buttons=data.cams.map((c,i)=>{
  const b=document.createElement('button');
  b.textContent=c.id;b.title=(i<9?i+1:['Z','X','R'][i-9])+'　'+c.title;b.onclick=()=>jump(i);
  $('cams').append(b);return b;
 });
 const movement=['KeyW','KeyS','KeyA','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'];
 window.addEventListener('keydown',e=>{
   if(e.altKey||e.metaKey||e.ctrlKey)return;
   if(movement.includes(e.code)){e.preventDefault();keys.add(e.code);return}
   if(e.code==='Tab')e.preventDefault();
   if(e.repeat)return;
   if(e.code==='Tab')document.body.classList.toggle('clear');
   else if(e.code==='KeyE')ride();
   else if(/^[1-9]$/.test(e.key))jump(+e.key-1);
   else if(['KeyZ','KeyX','KeyR'].includes(e.code))jump(9+['KeyZ','KeyX','KeyR'].indexOf(e.code));
 });
 window.addEventListener('keyup',e=>keys.delete(e.code));
 window.addEventListener('blur',()=>{keys.clear();drag=null});
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY]};
 canvas.onlostpointercapture=()=>drag=null;
 canvas.onpointermove=e=>{
  if(!drag)return;
  const gain=112/canvas.clientWidth;
  yaw=(yaw+(e.clientX-drag[0])*gain+540)%360-180;
  pitch=Math.max(-88,Math.min(88,pitch-(e.clientY-drag[1])*gain));
  drag=[e.clientX,e.clientY];free();dirty=true;
 };
 const on=(a,b)=>Number(keys.has(a)||keys.has(b));
 function walk(dt){
  if(riding||z!==level*18)return;
  const forward=on('KeyW','ArrowUp')-on('KeyS','ArrowDown');
  const side=on('KeyD','ArrowRight')-on('KeyA','ArrowLeft');
  if(!forward&&!side)return;
  const d=dt*3.65,parts=Math.max(1,Math.ceil(d/.035)),k=d/(parts*Math.hypot(forward,side));
  const u=Math.cos(yaw*rad),v=Math.sin(yaw*rad),dx=k*(forward*v+side*u),dy=k*(forward*u-side*v);
  if(!level&&(y+dy*parts<0||y+dy*parts>36))note("已到白模走查边界，首层开放 Y 0 到 36 米。");
  for(let i=0;i<parts;i++){
   if(clear(level,x+dx,y+dy)){x+=dx;y+=dy}
   else if(dx&&clear(level,x+dx,y))x+=dx;
   else if(dy&&clear(level,x,y+dy))y+=dy;
  }
  free();dirty=true;
 }
 let last=performance.now();
 function tick(now){
  if(riding){
   // 两扇门完全闭合后再移动。到站以后只打开当前层门。
   const elapsed=Math.max(0,now-riding),clamp=t=>Math.max(0,Math.min(1,t));
   const f=clamp((elapsed-350)/2800),h=f*f*(3-2*f);
   closed=clamp(Math.min(elapsed,3500-elapsed)/350);
   z=carZ=18*(level?1-h:h);dirty=true;
   $('ride').textContent=elapsed<350?'关门中':elapsed<3150?'换层中':'开门中';
   if(elapsed>=3500){level=1-level;riding=false;keys.clear();note(level?'已到高台。转向 103° 斜走到 A，沿栏边前往 F。':'已到街面。转向 90° 走出轿厢。')}
  }else walk(Math.min(.085,Math.max(0,(now-last)*.001)));
  last=now;
  if(since&&now>since){msg.textContent='';since=0}
  if(dirty){
   if(!riding)$('ride').textContent=car()?(level?'E　下到街面':'E　上观景台'):'E　乘梯';
   draw();
  }
  requestAnimationFrame(tick);
 }
 jump(0);requestAnimationFrame(tick);
}
start().catch(e=>{msg.textContent='无法载入白模。'+e.message;console.error(e)});
</script></html>"""


def main():
    geometry, data = payload()
    DST.parent.mkdir(parents=True,exist_ok=True)
    DST.write_text(PAGE.replace('@MESH@',geometry).replace('@DATA@',data),encoding='utf-8')
    print('离线走查页已生成',DST)


if __name__=='__main__':
    main()