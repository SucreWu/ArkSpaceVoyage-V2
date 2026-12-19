"""用同一相位表驱动水腹、朝外的薄沿和母海。按机位检查局部透明覆盖。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from matlib import *

WPO="""
float3 p=PointWS.yxz*.01;
float a=.157*p.x+.214*p.y+.049*p.z+.71*sin(p.y*.107);
float b=.482*p.x-.29*p.y+.25*sin(.29*p.y-.07*p.x);
float ca=cos(a),sa=sin(a),cb=cos(b),sb=sin(b);
float3 d=Phase.x*float3(.115*ca,.037*ca,.174*sa)
    +Phase.y*float3(.115*sa,.037*sa,-.174*ca)
    +Phase.z*float3(-.031*sb,.029*sb,.059*cb)
    +PhaseLast*float3(.031*cb,-.029*cb,.059*sb);
return 100.*saturate(Paint.r)*d.yxz;
"""
TIDE="""
float3 p=PointWS.xyz*.01;
float2 st=(p.xy+float2(.28,-.97)*p.z);
float2 uv=st*float2(.033,.049)+float2(.004,-.003)*Drift;
float4 large=Texture2DSample(FieldT,FieldTSampler,uv);
float4 medium=Texture2DSample(FieldT,FieldTSampler,st*float2(.087,.123)+(large.rg-.5)*.145+float2(-.012,.008)*Drift);
float4 fine=Texture2DSample(FieldT,FieldTSampler,st*float2(.218,.506)+(medium.rg-.5)*.093+float2(.027,.013)*Drift);
float3 normal=normalize(FaceWS+float3((large.xy-.5)*.6+(medium.xy-.5)*.43+(fine.xy-.5)*.28,0.));
float3 view=normalize(Sight);
float rim=pow(1.-saturate(abs(dot(normal,view))),2.6);
float slope=saturate(.48+.45*normal.y-.27*normal.x);
float ripples=large.a*.53+medium.a*.36+fine.a*.11;
float opening=saturate(1.-length((p.xy-float2(75.,-16.))*float2(.032,.039)));
float edge=saturate(Paint.g*.8+Paint.b*.26);
float wet=saturate(.32*ripples+.44*edge+.34*opening+.15*rim+.07*slope);
float foam=saturate((medium.b+.45*fine.b)*(.14+.8*edge+.27*opening)*(.4+large.a));
float flecks=smoothstep(.55,.98,fine.b)*smoothstep(.46,.86,medium.a);
float back=1.-smoothstep(14.,76.,abs(p.y+23.));
float3 belly=lerp(float3(.002,.013,.03),float3(.009,.15,.221),saturate(wet*wet*2.46));
float3 green=lerp(float3(.006,.22,.205),float3(.052,.92,.57),saturate(slope*.43+rim*.22+ripples*.61));
float3 body=lerp(belly,green,saturate(edge*.88+.41*opening+.125*back*ripples));
body*=.51+.69*ripples+.4*rim;
float ridge=smoothstep(.62,.96,Paint.g)*(.1+.9*smoothstep(.2,.85,large.a));
float transmit=opening*opening*(.24+.65*medium.a);
body+=float3(.036,.60,.53)*transmit;
body+=float3(.48,.93,.84)*(foam*.82+flecks*.33)*(1.+edge*.62);
body+=float3(1.6,1.,.46)*ridge*(.05+.31*rim+.42*medium.b);
body+=pow(saturate(dot(reflect(-view,normal),normalize(float3(.31,-.49,-.72)))),31.)*float3(.156,.40,.48);
return body;
"""
def sea():
    g=Graph('M_CT_Ocean',False,True)
    offset(g,'世界米制双行波','PointWS Paint Phase PhaseLast',WPO)
    glow(g,'深青水腹、卷面厚度与受光变化','PointWS Paint FaceWS Sight Drift FieldT',TIDE)
    g.done()
    g=Graph('M_FX_Lip',False,True,'TRANSLUCENT')
    offset(g,'薄沿与水腹共相位','PointWS Paint Phase PhaseLast',WPO)
    glow(g,'薄沿透入的斜光','PointWS FaceWS Sight Paint Drift FieldT',"""
float2 p=(PointWS.xy+float2(.28,-.97)*PointWS.z)*.0014;
float4 s=Texture2DSample(FieldT,FieldTSampler,p+float2(.02,.009)*Drift);
float g=pow(saturate(1.-abs(dot(Sight,normalize(FaceWS)))),2.);
return float3(.033,.96,.57)+float3(2.62,1.95,.76)*(s.b*.9+g*.24)*Paint.g;
""")
    opacity(g,'Paint PointWS FieldT Drift Trans',"""
float4 f=Texture2DSample(FieldT,FieldTSampler,PointWS.xy*.0019+float2(.007,-.012)*Drift);
return Trans*smoothstep(.29,.86,Paint.g)*(.065+.46*f.b+.23*f.a);
""")
    g.done()
    g=Graph('M_FX_Shoal',False,True)
    offset(g,'鱼群横游与摆尾','UVa Drift',"""
float wave=sin(Drift*5.2+UVa.y*11.+UVa.x*4.2)-sin(UVa.y*11.+UVa.x*4.2);
float flex=1.-smoothstep(-1.,.2,UVa.x);
return float3(16.*flex*wave,(18.+12.*UVa.y)*Drift,6.*sin(Drift*.95+UVa.y*6.));
""")
    glow(g,'鱼影不同水深','UVa','return lerp(float3(.003,.026,.029),float3(.005,.107,.115),UVa.y);')
    g.done()
    g=Graph('M_FX_Shafts',False,True,'ADDITIVE')
    glow(g,'斜穿街谷的窄光片','UVa PointWS Paint Drift',"""
float f=UVa.x;
float band=.50+.32*sin(f*14.+Paint.g*7.+Drift*.36)+.17*sin(f*43.-Drift*.24);
float cone=pow(saturate(4.*f*(1.-f)),2.);
float fade=pow(saturate(1.-UVa.y),.82)*smoothstep(.0,.075,UVa.y);
return float3(1.86,1.25,.58)*fade*cone*(.32+band*.67);
""")
    opacity(g,'TintA','return .47*TintA;')
    g.done()

def distant():
    g=Graph('M_CT_Apartments',False,True)
    glow(g,'窗套、分户、内侧帘影与暖光','Paint TintA PointWS UVa UVb Sight FaceWS',"""
float2 pos=UVa.xy;
float2 room=float2(pos.x*.578,(PointWS.z*.01-UVb.x)/max(.4,UVb.y)+.5);
float cell=floor(room.x)*.738+TintA*11.;
float id=frac(sin(cell*14.149)*473.23);
float2 st=frac(room);
float jamb=smoothstep(.012,.046,min(st.x,1.-st.x))*smoothstep(.035,.12,min(st.y,1.-st.y));
float edge=smoothstep(.06,.23,st.y);
float occupied=smoothstep(.23,.52,id);
float interior=frac(room.x+.09*Sight.x+.16*Sight.y);
float blind=smoothstep(.01,.045,abs(interior-.2-.31*id));
float curtain=.5+.5*smoothstep(.06,.09,abs(interior-.32));
float lamp=smoothstep(.0,.41,1.-length((float2(interior,st.y)-float2(.49,.69))*float2(1.85,3.3)));
float3 day=float3(.018,.039,.048)*(.8+1.3*TintA);
float3 c=Paint.rgb*(.45+1.18*TintA)*(.12+occupied*(.35+.6*edge))*(.57+.43*blind)*curtain;
c+=occupied*lamp*float3(1.22,.81,.47);
return lerp(float3(.024,.032,.033),day+c,jamb);
""")
    g.done()
    g=Graph('M_CT_Warm',False,True)
    glow(g,'列车车厢与返程标志','Paint','return Paint.rgb*2.35;')
    g.done()
    g=Graph('M_CT_GlassSide',False,True,'TRANSLUCENT')
    glow(g,'舷窗暗面','FaceWS Sight','return float3(.011,.024,.055)*(.45+.55*abs(dot(FaceWS,Sight)));')
    opacity(g,'Pane','return .19*Pane;')
    g.done()
    g=Graph('M_CT_Stars',False,True)
    glow(g,'舷外星光','Paint','return float3(.69,.78,1.)*1.85;')
    g.done()
    g=Graph('M_CT_Planet',False,True)
    glow(g,'球体上的大气弧线','PointWS FaceWS Sight FieldT',"""
float3 n=normalize(FaceWS);
float rim=pow(saturate(1.-abs(dot(n,normalize(Sight)))),4.);
float2 pos=PointWS.xy*.00011+PointWS.z*float2(.00008,.00043);
float4 field=Texture2DSample(FieldT,FieldTSampler,pos);
float t=saturate(dot(n,normalize(float3(-.73,-.46,.81))));
return lerp(float3(.006,.023,.075),float3(.054,.215,.42),t)*(field.a+.46)+float3(.47,.853,1.44)*rim;
""")
    g.done()

def finish():
    materials={}
    for m in index['materials']:
        if m.endswith('_Foliage'):materials[m]='M_Foliage'
        elif m.endswith('_W2'):materials[m]='M_CT_Ocean'
        elif m.endswith('_Glass'):materials[m]='M_Glass'
        else:materials[m]=m
    rows=load(inp/'ue_load.json')
    for f,v in rows.items():
        if 'slots' not in v:continue
        mesh=lib.load_asset('/Game/D07/Meshes/'+f)
        for j,k in enumerate(v['slots']):
            target=materials.get(k,k)
            ref=lib.load_asset(OUT+'/'+target)
            if not ref:raise RuntimeError('缺少材质 '+target)
            materials[k]=target
            mesh.set_material(j,ref)
        save(mesh)
    (ROOT/'Content'/'Survey'/'slots.json').write_text(json.dumps(materials,ensure_ascii=False),'utf8')
    u.log('完成静态网格材质绑定 '+str(len(materials)))

if __name__=='__main__':
    sea()
    distant()
    finish()
