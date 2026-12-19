"""与主角分离的邻台尺度参照和原线过渡机位。"""
from kit import *
import near

def adjacent():
    group('West')
    box('Deck_Back',(-34,13,13.38),(-30.3,18.5,17.58),'dark',.06)
    slab('Deck_Side',[(-31,14.05),(-23.55,14.05),(-22.35,15.25),(-22.35,18.6),(-31,18.6)],17.48,18,'shell',.035)
    for y in (14.6,17.87):
        rib('Deck_Knee',[(-31,11.05),(-29,11.05),(-22.96,17.58),(-25.10,17.58)],y,y+.48,'dark',.065)
    edge=[(-30.7,14.1),(-23.55,14.1),(-22.4,15.25),(-22.4,18.5),(-30.7,18.5)]
    for a,b in zip(edge,edge[1:]):
        beam('Deck_Handle',(*a,19.08),(*b,19.08),.044)
        beam('Deck_Heel',(*a,18.08),(*b,18.08),.08)
        beam('Deck_Post',(*a,18),(*a,19.1),.042)
    group('Visitors')
    for label,x,y,coat,pants in [('Visitor_One',-24.6,17,near.D,near.S),('Visitor_Two',-23.65,17,near.L,near.D)]:
        p=near._person(label,x,y,1,coat,pants)
        for s in (-1,1):
            el=p(.11,s*.24,.99)
            near._pad(label+'_Upper',p(.115,s*.187,1.40),el,.076,.057,coat)
            near._pad(label+'_Fore',el,p(.334,s*.21,.85),.056,.034,coat)
            near._pad(label+'_Palm',p(.334,s*.21,.85),p(.385,s*.20,.78),.042,.035,near.S)
    for o in bpy.data.collections['Visitors'].objects:
        o.location.z+=18.

def route():
    group('02_Walk')
    for label,x,y,z,yaw,pitch,tag in [
        ('BG25',-9.585,4.4125,0,8.74,9.9575,'刚出暗檐'),
        ('BG75',-10.755,7.2375,0,12.22,9.8725,'靠近取餐人'),
        ('GD25',-11.005,9.9875,0,-6.53,6.6225,'转看檐下'),
        ('GD75',-10.335,12.6625,0,-47.51,.2075,'转到柜台'),
        ('DH',-10,17.55,0,-108,-6,'沿街越过窗口'),
        ('HJ',-14.70,20.9,0,-97,2,'从亭后转向家门'),
        ('Inside',-25,20,0,93,-4,'室内回望'),
        ('Service',-20.5,19.88,0,180,-4,'亭后通道'),
        ('Lower',-22,6,0,-90,0,'街面梯口'),
        ('Cab',-34,6,0,90,-4,'轿厢内平视'),
        ('Upper',-34,6,18,90,-4,'到站看平台'),
        ('AF',-22,5,18,37,5,'平台移到右端'),
        ('Return',-25,4,18,-77,-4,'回梯'),
        ('Exit',0,6,0,0,4,'从左梯走向街心'),
        ('D06',20,30,0,90,1,'台阶旁平进入口'),
        ('D08',20,6,0,90,1,'近端平进入口'),
        ('Turn',0,6,0,-90,-4,'回到入口看地面方向')]:
        q=cam('Cam_'+label,(x,y,z+1.62),yaw,pitch)
        q['foot']=(x,y,z)
        q['label']=tag
        q['yaw']=yaw
        q['pitch']=pitch
