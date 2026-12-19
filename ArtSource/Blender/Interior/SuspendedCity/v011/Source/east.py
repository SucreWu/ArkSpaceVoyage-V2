"""树庭侧的错台。右上两层错开住户的开灯节奏，右下保留原 D06 入口轴线。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from east_steps import *

def crown(c):
    # 两段靠背放在既有弧形座面内，另外两段坐面留空给不同身高的使用者。
    b=c.box
    def point(t,r,h):
        return (r*cos(t),r*sin(t),h)
    for k,(center,sweep) in enumerate(((172.,57.),(-49.,48.))):
        c.part('Seat_'+str(k))
        def arc(t):return radians(center+(t-.5)*sweep)
        for f in (0.,.5,1.):
            a=arc(f)
            c.strut('Graphite',point(a,2.525,.324),point(a,2.414,.917),.081,.091,(-sin(a),cos(a),0.))
            c.rod('Bronze',point(a,2.463,.659),point(a,2.525,.659),.051,8)
        for z in (.569,.7,.825):
            r=2.509-(z-.45)*.195
            for i in range(7):
                a=arc(i/7);d=arc((i+1)/7)
                c.strut('Handrail' if z>.61 else 'Sage',point(a,r,z),point(d,r,z),.094,.062,(0.,0.,1.))
        for t in (.024,.974):
            a=arc(t)
            c.strut('Graphite',point(a,2.847,.443),point(a,2.817,.69),.07,.052,(-sin(a),cos(a),0.))
            c.strut('Titanium',point(a,2.426,.681),point(a,2.898,.693),.093,.063,(-sin(a),cos(a),0.))
    c.part('TreeBed')
    for i,angle in enumerate([-.34,.136,.691,1.386,1.895,2.243,2.744,3.48,4.037,4.479,4.95]):
        x,y,z=point(angle,1.941+.094*cos(7.*angle),.365)
        shoot(c,x,y,z,.483+.116*cos(angle*5.1),angle,.246,i%2)
    # 缓坡只是一道嵌平的金属接缝。主树根部与路面的高度不改变。
    c.part('TreeApron')
    n=48
    for i in range(n):
        a=i*pi*2./n;j=(i+1)*pi*2./n
        for r,d,k,col in [(2.901,3.017,.032,'Titanium'),(3.017,3.119,.013,'Petrol')]:
            c.panel(col,[point(a,r,k),point(a,d,k-.009),point(j,d,k-.009),point(j,r,k)])

def transit(c):
    b=c.box
    c.part('D06_Collar',(30.,3.27),2.211)
    # 厚框套在原入口两侧，真正的联通门留在最后一道门廊内。
    for y,sign in [(28.204,1),(31.788,-1)]:
        b('Basalt',20.286,21.597,y-.228,y+.228,.022,3.662,.127,1)
        b('Ceramic',20.146,20.677,y-.197,y+.197,.1,3.733,.104,1)
        b('Petrol',20.089,20.212,y-.166,y+.166,.04,.718,.066)
        b('Titanium',20.061,20.236,y-.176,y+.176,.631,.716,.024)
        b('Petrol',20.083,20.224,y-.195,y+.195,2.779,3.792,.071,1)
        b('Ink',20.127,20.168,y-.111,y+.111,1.129,1.658,.051)
        b('Teal',20.115,20.146,y-.068,y+.068,1.42,1.562,.017)
        b('Graphite',20.601,25.818,y-.211,y+.211,.011,.114,.047,2)
        b('Bronze',20.131,20.889,y-.163,y+.163,2.774,2.877,.032)
        c.strut('Titanium',(20.16,y,3.779),(21.746,y,4.554),.24,.241)
        # 延伸到门后的侧墙，按结构分缝，不重复入口编号。
        for i in range(3):
            x=21.63+i*1.331
            yy=y+.196*sign
            b('Sage' if i==1 else 'Bone',x,x+1.312,yy-.064,yy+.064,.124,2.846,.079,1)
        yy=y+.259*sign
        b('Copper',21.711,25.568,yy-.022,yy+.022,.836,.976,.021,1)
        b('Milk',21.727,22.121,yy-.024,yy+.024,2.427,2.523)
    b('Graphite',20.879,22.046,27.957,32.03,3.794,4.341,.182)
    b('Bone',20.747,22.311,27.9,32.049,4.245,4.59,.197,2)
    b('Copper',20.703,20.856,28.155,31.838,4.272,4.362,.022)
    # 原 D06 字牌位于 Z 3.18–3.6 米。灯具与支承都在字牌上方。
    for x in (22.159,24.987):lights(c,x,28.653,31.343,3.054)
    b('Graphite',25.407,25.68,28.466,31.541,2.747,3.063,.046)
    b('Wick',25.385,25.431,28.909,31.083,2.811,2.901,.016)
    c.part('D06_Apron')
    # 行进线上只使用嵌平的分缝，留出树池与入口之间的通行宽度。
    for y in (28.871,31.129):
        b('Petrol',16.09,25.73,y-.04,y+.04,.001,.009)
        b('Bronze',19.52,25.66,y-.016,y+.016,.009,.012)
    b('Titanium',20.227,20.628,28.474,31.529,.001,.014,.071,2)
    for i in range(3):
        b('Graphite',20.289+i*.12,20.343+i*.12,28.471,31.533,.014,.018)
    for y in (32.142,35.614):
        b('Sage',14.691,19.724,y-.063,y+.063,.0,.006)
    b('Titanium',19.514,19.763,32.123,35.666,.0,.009,.043,2)
    b('Graphite',19.871,20.932,31.718,31.953,.01,.543,.063,2)

def seat(c):
    b=c.box
    # 原门柱外侧的连座，面对树冠。只占地面行走区以外。局部正 X 指向树。
    c.part('Bench_Chassis',(3.86,2.91),2.166)
    b('Bone',.013,1.841,.414,7.468,.012,.271,.227,2)
    b('Petrol',1.742,1.882,.692,7.207,.061,.16,.022,1)
    b('Graphite',.187,1.946,2.147,5.727,.253,.418,.118,2)
    for i in range(4):
        x=1.171+i*.208
        b('Handrail',x,x+.191,2.136,5.758,.408,.48,.016,1)
    for y in (2.321,3.999,5.548):
        c.strut('Titanium',(1.166,y,.399),(.957,y,1.055),.087,.071)
    for i in range(3):
        x=1.098-i*.039
        b('Oak',x,x+.053,2.258,5.632,.615+i*.144,.744+i*.144,.019)
    c.part('Courtyard_Box')
    planter(c,1.421,1.235,.267,1.452,.803,.625,0,'Sage',1.42)
    planter(c,1.174,6.626,.266,1.524,.856,.501,1,'Petrol',1.51)
    planter(c,.618,3.882,.263,3.451,.673,.654,1,'Bone',1.09)
    # 一扇竖帘和一组浅层窗台，沿用原入户窗的金属套口。
    with c.shift(-1.508,2.711,1.024):
        aperture(c,'Shop',2.239,2.097,.859,.319)
    c.part('Courtyard_Lamp')
    b('Graphite',-1.314,.38,.634,6.53,3.279,3.454,.107,2)
    b('Petrol',.306,.437,.697,6.45,3.329,3.459,.027,2)
    lights(c,.076,2.806,4.859,3.276)

def balconies(c):
    # 按原立柱间净距放窗，不让层层栏杆连成一条线。
    b=c.box
    c.part('StepGallery',(10.451,7.726),2.74)
    b('Basalt',.161,2.455,7.137,13.107,4.827,5.195,.222,2)
    b('Chalk',.236,2.59,7.053,13.182,5.158,5.366,.236,2)
    b('Sage',2.525,2.609,7.214,13.052,5.197,5.274,.021)
    for y in (7.533,12.673):clamp(c,1.376,y,4.839,1.016,.771,1)
    guard(c,2.434,7.247,12.983,5.367,1.39,1.115,5)
    c.part('StepGarden')
    planter(c,2.017,11.746,5.362,2.058,.578,.593,0,'Sage',1.81)
    planter(c,2.024,7.995,5.361,1.168,.503,.614,1,'Sand',1.419)
    with c.shift(.293,7.491,5.734):
        aperture(c,'Dayroom',5.339,2.291,.938,.693)
    c.part('StepSunshade')
    b('Chalk',.004,1.917,7.129,13.065,8.224,8.417,.212,2)
    b('Graphite',1.812,1.938,7.447,12.783,8.203,8.294,.031,2)
    for y in (7.54,12.674):clamp(c,.405,y,8.227,1.398,.903,1)
    # 这层的遮阳檐与电梯轴线断开，保留原顶边和车底的透空。
    with c.shift(.181,7.521,9.595):
        aperture(c,'HighQuiet',5.167,2.145,.425,1.281)
    c.part('UpperTrough')
    b('Sage',.159,1.467,7.258,12.969,9.007,9.466,.112,2)
    planter(c,1.157,10.178,9.458,3.211,.392,.449,1,'Bone',1.344)
    # 靠楼梯的上层进深变浅，把雨棚放在另一侧。
    with c.shift(.167,.437,5.464):
        aperture(c,'StairRoom',4.784,2.103,.284,.968)
    with c.shift(.169,.301,9.891):
        aperture(c,'Morning',5.492,1.876,.914,.243)
    c.part('HighTouch')
    b('Ceramic',.218,2.137,.133,6.141,9.212,9.491,.153,2)
    b('Petrol',1.998,2.173,.341,5.921,9.232,9.304,.021,1)
    guard(c,2.017,.291,5.989,9.493,.899,1.067,5)
    planter(c,1.661,1.603,9.476,2.229,.465,.556,1,'Sage',1.534)
    pot(c,1.588,5.387,9.489,.609,.267)
    for y in (.413,5.79):clamp(c,.254,y,9.223,1.761,1.044)
    c.part('NarrowReturn')
    b('Bone',-.113,.473,14.062,15.597,5.237,12.156,.149)
    blind(c,.485,14.276,15.302,7.945,10.026,8)
    with c.shift(.504,14.184,5.77):aperture(c,'Small',1.336,1.735,.679,.26)

def create(label,folder):
    fresh(label)
    east_cut()
    trees=Cell('TreeDeck',(12.,25.,0.));crown(trees)
    portal=Cell('Transfer',(0.,0.,0.));flights(portal);transit(portal)
    if label=='RightFinish':handguard(portal)
    garden=Cell('StepGarden',(23.8,36.,0.),180)
    balconies(garden)
    with garden.shift(1.8,8.,0.):seat(garden)
    package(label,'TE',[trees,portal,garden],folder)
if __name__=='__main__':create(*sys.argv[sys.argv.index('--')+1:])
