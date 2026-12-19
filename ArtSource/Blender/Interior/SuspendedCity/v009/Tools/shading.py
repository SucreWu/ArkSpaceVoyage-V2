"""近景保留移动受光，暖窗和海面用独立无光照材质；只在实际接收面叠加聚光。"""
from matlib import *
caustic="""
float3 p=PointWS.xyz*.01;
float3 n=normalize(FaceWS);
float2 hit=p.xy+float2(.28,-.91)*p.z;
float2 q=(hit+float2(p.z*.32,p.x*.17))*.067;
float4 uv0=Texture2DSample(FieldT,FieldTSampler,q+float2(.009,.004)*Drift);
float4 uv1=Texture2DSample(FieldT,FieldTSampler,q*1.87+uv0.xy*.083+float2(-.018,.009)*Drift);
float wglint=saturate(uv0.b*.93+uv1.b*.44)*(.21+.79*uv0.a);
float lane=1.-smoothstep(4.,28.,abs(hit.y-6.+9.*sin(hit.x*.116)));
float reached=lane*smoothstep(5.5,15.,p.x)*(1.-smoothstep(77.,119.,p.x));
float shade=saturate(dot(n,normalize(float3(.28,-.91,1.)))*1.55);
float waterLight=Caus*reached*wglint;
"""
# 贴图底色在着色器中已转为线性。AO 只对环境项生效一次。
def foreground():
    ref=index['materials']['M_SC_Kiosk_Frame_Body']
    g=Graph('M_Kit',True)
    base=g.sample('Base',ref['Base'])
    orm=g.sample('ORM',ref['ORM'])
    normal=g.sample('Normal',ref['Normal'])
    g.output(normal,'NORMAL')
    g.output((orm,'R'),'AMBIENT_OCCLUSION')
    solid(g,base,(orm,'G'),(orm,'B'))
    glow(g,'暖柜与外部漫反射','PointWS FaceWS BaseValue ORMValue',"""
float3 p=PointWS.xyz*.01;
float counter=(1.-smoothstep(1.,3.5,abs(p.y+14.7)))*(1.-smoothstep(1.5,3.8,abs(p.x-15.6)))*(1.-smoothstep(1.9,3.3,p.z));
float gallery=(1.-smoothstep(0.,2.,abs(p.y+23.)))*smoothstep(16.,19.,p.x)*(1.-smoothstep(22.,24.,p.x));
float tone=.6+.4*saturate(FaceWS.z*.65+.5);
float3 fill=float3(.155,.201,.245)*tone+float3(.52,.253,.093)*(counter+gallery*.60);
float polished=ORMValue.b;
return fill*(.79+.21*polished)*BaseValue.rgb*(.35+.65*ORMValue.r);
""")
    kit=g.done()
    for name,row in index['materials'].items():
        if row['kind']=='Body':instance(name,kit,row)
    g=Graph('M_Foliage',True,True,'MASKED')
    leaf=g.sample('Base',index['materials']['M_SC_Arbor_Foliage']['Base'])
    g.nodes['Mask']=(leaf,'A')
    g.output(g.code('叶片裁切','Mask Crown','return Mask*Crown;',1),'OPACITY_MASK')
    solid(g,g.code('向阳叶肉','BaseValue PointWS','return BaseValue.rgb*float3(1.06,1.,.68)*(.83+.22*saturate(PointWS.z*.001));'),.69)
    glow(g,'叶背漫射','BaseValue FaceWS PointWS','return BaseValue.rgb*float3(.53,.55,.31)*(.54+.52*saturate(PointWS.z*.001));')
    offset(g,'以叶柄为轴吹动','PointWS UVa Wind',"""
float phase=.0086*PointWS.y-.0047*PointWS.x+.0038*PointWS.z;
float theta=Wind*1.772;
float turn=sin(phase+theta)-sin(phase);
return float3(2.2,-1.05,1.1)*turn*pow(saturate(1.-UVa.y),1.3)*saturate(PointWS.z*.0013);
""")
    g.done()
    g=Graph('M_Glass',False,True,'TRANSLUCENT')
    glow(g,'柜罩的薄层反射','FaceWS Sight PointWS',"""
float3 r=reflect(-normalize(Sight),normalize(FaceWS));
float sky=smoothstep(-.34,.72,r.z);
float edge=pow(saturate(dot(r,normalize(float3(.32,-.75,.55)))),18.);
return lerp(float3(.068,.112,.123),float3(.43,.68,.77),sky)+float3(2.5,1.42,.45)*edge;
""")
    opacity(g,'FaceWS Sight Pane','float f=1.-saturate(abs(dot(normalize(FaceWS),normalize(Sight))));return Pane*(.038+.24*f*f*f);')
    g.done()

def people():
    g=Graph('M_CT_People',True,True,skin=True)
    base=g.code('区分皮肤、头发与织物','Paint UVa UVb',"""
float weave=sin(UVa.x*670.)*sin(UVa.y*510.);
float fabric=smoothstep(.4,.6,UVb.x)*(1.-smoothstep(.7,.9,UVb.x));
return Paint.rgb*(1.+fabric*.04*weave);
""")
    solid(g,base,g.code('保留每种材料的粗糙度','TintA UVb','return max(.38,TintA);',1))
    glow(g,'取餐窗暖光与冷轮廓','Paint PointWS FaceWS Sight UVb',"""
float3 n=normalize(FaceWS);
float3 p=PointWS.xyz*.01;
float skin=1.-smoothstep(.14,.3,UVb.x);
float rim=pow(1.-saturate(abs(dot(n,normalize(Sight)))),3.);
float fromCase=saturate(dot(n,normalize(float3(15.5,-14.47,2.06)-p))*.65+.42);
float3 indirect=float3(.19,.23,.264)*(.74+.32*n.z)+float3(.85,.48,.21)*(.14+fromCase*.80);
return Paint.rgb*indirect+rim*(.34+.66*skin)*float3(.096,.06,.024);
""")
    g.done()

def receivers():
    for key in ['Wall','Metal','Paving']:
        g=Graph('M_CT_'+key,True)
        tile=key=='Paving'
        metal=key=='Metal'
        spacing='float2(2.25,1.12)' if tile else 'float2(3.45,2.12)'
        code="""
float3 p=PointWS.xyz*.01;
float2 grid=UVa/SPAN;
float2 distances=abs(frac(grid+.5)-.5)*SPAN;
float fade=1.-smoothstep(8.,48.,length(p.xy));
float trim=smoothstep(.003,.018,min(distances.x,distances.y));
float3 base=Paint.rgb*(1.-.56*(1.-trim)*(.33+.67*fade));
float4 f=Texture2DSample(FieldT,FieldTSampler,UVa*.095);
float3 d=base*(.87+.22*f.a+.04*f.y);
float2 hit=p.xy+float2(.28,-.91)*p.z;
float2 q=(hit+float2(p.z*.32,p.x*.17))*.067;
float4 v=Texture2DSample(FieldT,FieldTSampler,q+float2(.009,.004)*Drift);
float4 w=Texture2DSample(FieldT,FieldTSampler,q*1.87+v.xy*.083+float2(-.018,.009)*Drift);
float reach=(1.-smoothstep(4.,29.,abs(hit.y-6.+9.*sin(hit.x*.116))))*smoothstep(5.5,15.,p.x)*(1.-smoothstep(77.,119.,p.x));
float caustics=Caus*reach*saturate(v.b*.93+w.b*.44)*(.21+.79*v.a);
return d*(1.+float3(2.8,2.4,1.68)*caustics);
""".replace('SPAN',spacing)
        if metal:code='return Paint.rgb;'
        base=g.code('板缝与定向聚光的接收面','Paint' if metal else 'PointWS Paint UVa FieldT Drift Caus',code)
        solid(g,base,.44 if tile else .39 if metal else .68,.32 if metal else .04)
        glow(g,'退台的环境反射','Paint PointWS FaceWS Sight',"""
float3 p=PointWS.xyz*.01;
float3 n=normalize(FaceWS);
float3 r=reflect(-normalize(Sight),n);
float rim=pow(saturate(1.-abs(dot(n,normalize(Sight)))),3.);
float front=smoothstep(3.,14.,p.x);
float distanceFade=smoothstep(52.,145.,p.x);
float ambient=(.3+front*.7)*(.72+.32*n.z);
float3 shadow=Paint.rgb*(float3(.163,.217,.27)*ambient+float3(.17,.078,.019)*(1.-abs(n.z))*(1.-smoothstep(0.,10.,p.z)));
float3 sheen=rim*float3(.064,.087,.093)*front;
return shadow+sheen+distanceFade*float3(.054,.082,.09);
""")
        g.done()

