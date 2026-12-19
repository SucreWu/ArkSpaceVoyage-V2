"""受限在浪口下方的局部散射。海面与远街的几何、曝光和白平衡一律不变。"""
from loom import *
def pencil():
    m=M['SC_Tide']
    g=Graph(m)
    b=g.b.inputs
    b['Coat Weight'].default_value=.043
    b['Specular IOR Level'].default_value=.216
    # 掠射的暖色镜面容易压暗卷面，压低高光并保留内侧冷色。
    b['Specular Tint'].default_value=col('7ABFDA')
    b['Coat Tint'].default_value=col('89C0CD')
    O['Cool_Tide'].data.energy=1710
    O['Cool_Tide'].data.shape='DISK'
    O['Cool_Tide'].data.size=20
    # 海面附近的反光只保留小范围方向提示。
    O['Wave_Fill'].data.energy=420
    O['Ocean_Key'].data.energy=613
    # 深色玻璃对比车窗与车底，防止过曝。
    M['SC_MetroInside'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.65
    O['Tree_Fill'].location=(6.4,26.7,16.04)
    O['Tree_Fill'].rotation_euler=V((5.6,-1.7,-9.04)).to_track_quat('-Z','Y').to_euler()
    O['Tree_Fill'].data.energy=5402
    O['Tree_Fill'].visible_glossy=False
def haze(fan=False):
    m=M.new('SC_FractureLight')
    # 从空节点树建立体积。材质不带表面或环境雾层。
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    g=Graph(m)
    g.out.is_active_output=False
    out=g.n('OutputMaterial')
    out.is_active_output=True
    g.out=out
    p=g.position()
    x,y,z=g.axis(p)
    q=g.add(z,-37.4)
    u=g.add(g.add(x,23.676641),g.mul(q,.53))
    v=g.add(g.add(y,-79.894934),g.mul(q,-.51))
    along=g.add(u,g.mul(-.323,v))
    # 以与太阳平行的局部光束穿过 W2。有限厚度中的散射与一次前向亮度近似，与深度真实相交。
    broad=g.mul(g.rng(g.mth('ABSOLUTE',v),16,2),g.rng(g.mth('ABSOLUTE',along),8,1))
    fine=g.rng(g.noise(g.plane(along,v),.83,2,.38,.089),.36,.635,.04,1)
    t=g.rng(z,8,37,0,1)
    mask=g.mul(g.mul(broad,t),g.mul(g.add(.22,g.mul(.78,fine)),g.rng(z,38.37,36.35)))
    if fan:
        # 一条宽束拆成三个有间隔的透光区，避免成为均匀的聚光筒。
        h=g.add(u,g.mul(v,.147))
        def slat(shift,wide,level):
            val=g.rng(g.mth('ABSOLUTE',g.add(h,-shift)),wide,.075,0,level)
            return g.mul(val,val)
        shards=g.add(g.add(slat(-5.4,3.7,.87),slat(-2.1,1.75,.79)),g.add(slat(.36,4.27,.82),slat(5.9,3.76,.55)))
        volume=g.mul(g.rng(g.mth('ABSOLUTE',v),16,4),g.rng(g.mth('ABSOLUTE',h),12,3))
        fan_amount=g.add(shards,g.mul(.117,volume))
        taper=g.mul(g.rng(z,1,37,.024,1),g.rng(z,39.42,36.92))
        mask=g.mul(g.mul(g.mul(fan_amount,volume),taper),g.add(.29,g.mul(.79,fine)))
    amount=g.mul(mask,g.factor('Shaft',1,'浪口局部散射'))
    n=g.n('VolumePrincipled')
    n.inputs['Color'].default_value=col('FFE5BD')
    n.inputs['Anisotropy'].default_value=.23
    g.link(g.mul(amount,.0085),n.inputs['Density'])
    g.link(g.mul(amount,.054),n.inputs['Emission Strength'])
    n.inputs['Emission Color'].default_value=col('FFD994')
    g.link(n.outputs[0],out.inputs['Volume'])
    g.arrange()
    vol=box('Glow','Shaft_Main',(-41,39,0),(13,99,39.6),m)
    vol.display_type='WIRE'
    vol['role']='ignore'
    vol.visible_shadow=vol.visible_diffuse=vol.visible_glossy=vol.visible_transmission=False
    S.cycles.volume_bounces=0
    S.cycles.volume_step_rate=1.5
    S.cycles.volume_max_steps=42
    if fan:S.cycles.volume_max_steps=64
