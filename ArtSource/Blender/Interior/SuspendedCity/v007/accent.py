"""保留原物体边界，只在实墙、主树和灯口检查侧向受光。"""
from loom import *
def cast():
    def area(n,at,target,size,power,hue,ratio=.48):
        d=bpy.data.lights.new(n,'AREA')
        d.energy=power
        d.shape='ELLIPSE'
        d.size=size;d.size_y=size*ratio
        d.color=col(hue)[:3]
        o=obj('Glow',n,d)
        o.location=at
        o.rotation_euler=(V(target)-V(at)).to_track_quat('-Z','Y').to_euler()
        o.visible_glossy=False
    area('Wave_Skirt',(-27.37,78.73,36.08),(-19.1,71.73,24.13),13,12900,'FFD58E',.27)
    area('Kiosk_Rim',(-10.61,15.93,5.6),(-14.22,16.09,1.3),2.21,195,'FFD48D')
    area('Near_Amber',(-19.12,23.72,28.37),(-23.27,16.38,18.00),6.9,3850,'FFCC82',.24)
    area('Reveal',(-9.41,16.0,8.92),(-17.4,18.11,1.25),4.2,733,'FFD089')
    area('Limb',(-17.62,74.19,39.74),(-24.61,80,39.18),4.9,2280,'93EADB')
    area('North_Rim',(6.2,138.8,31.6),(2.1,144,35.88),24.7,6120,'759DAF',.33)
    # 居住体在地面保持冷暖交错，玻璃栏板保持可见。
    O['Way_High'].data.energy=6840
    O['Tree_Fill'].data.energy=7890
    O['Cool_Tide'].data.energy=690
    O['Shop_Fill'].data.energy=58
