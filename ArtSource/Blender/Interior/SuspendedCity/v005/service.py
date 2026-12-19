"""后场工作面、餐具与折口纸袋。平放与递出时使用同一件袋子。"""
from form import *
from body import block,P,G,T,B,I,A
def lathe(name,x,y,z,profile,mat):
    rings=[]
    for r,h in profile:
        rings.append([(x+r*cos(tau*j/32),y+r*sin(tau*j/32),z+h) for j in range(32)])
    return loft(name,rings,mat,0,True)

def build():
    group('Service')
    block('Prep_Base',-18.783,-18.15,13.256,17.94,0,.952,G,.018)
    block('Prep_Top',-18.79,-18.106,13.251,17.967,.951,1.0,T,.018)
    for y,u in [(13.3,14.54),(14.55,15.77),(15.78,17.066),(17.076,17.946)]:
        block('Prep_Back',-18.799,-18.725,y,u,1.003,3.069,G,.008)
        block('Prep_Doors',-18.178,-18.133,y,u,.131,.896,'sage',.014)
    for y in [13.45,15.733,17.83]:
        block('Upright',-18.731,-18.658,y-.031,y+.031,1.24,2.61,T,.009)
        for z in [1.544,2.127]:
            section('Prep_Gusset',[(-18.659,z-.158),(-18.342,z),(-18.659,z)],y-.016,y+.016,T,.006)
    for z in [1.544,2.127]:
        block('Rack',-18.693,-18.316,13.359,17.92,z,z+.048,'oak',.011)
        block('Rack_Edge',-18.317,-18.301,13.369,17.91,z,z+.04,B,.005)
    for y,z,count in [(13.753,1.592,4),(14.096,1.592,3),(17.564,1.592,4),(16.122,2.175,5),(16.51,2.175,3)]:
        for i in range(count):
            lathe('Prep_Bowl',-18.493,y,z+.035*i,[(.05,0),(.053,.015),(.096,.046),(.112,.079),(.114,.095),(.108,.096),(.102,.078),(.087,.049),(.042,.018)],'cream')
    for y,z in [(14.671,1.592),(15.294,1.592),(14.01,2.175),(14.632,2.175),(15.255,2.175)]:
        soft('Prep_Box',-18.672,-18.354,y-.287,y+.287,z,z+.213,.027,'oak',.01)
        soft('Box_Cap',-18.678,-18.348,y-.294,y+.294,z+.214,z+.244,.023,'shell',.006)
        block('Inset_Grip',-18.355,-18.345,y-.068,y+.068,z+.133,z+.172,I,.004)
    for i,y in enumerate([16.21,16.43,16.65,17.07,17.263]):
        z=1.592 if i<=2 else 2.175
        lathe('Jar',-18.493,y,z,[(.062,0),(.078,.012),(.078,.196),(.058,.214),(.06,.232)],T)
        rod('Jar_Lid',(-18.493,y,z+.232),(-18.493,y,z+.261),.068,'oak',32,.006)
    group('Parcel')
    # 两端向内压成风琴褶，保留袋底、侧折、折口三段宽度。
    x,y=-14.18,16.24
    def pleat(dx,dy,z,inset):
        pts=[(-dx,-dy),(-dx*.59,-dy+.003),(0,-dy+inset),(dx*.59,-dy+.003),(dx,-dy),
          (dx,.0),(dx,dy),(dx*.59,dy-.003),(0,dy-inset),(-dx*.59,dy-.003),(-dx,dy),(-dx,0)]
        return [(x+a,y+b,z) for a,b in pts]
    loft('Bag_Body',[pleat(.078,.105,1,.003),pleat(.081,.108,1.029,.015),pleat(.082,.108,1.191,.042),pleat(.056,.105,1.235,.03),pleat(.015,.102,1.281,.003)],'paper',.0012)
    section('Bag_Lip',[(-14.198,1.264),(-14.198,1.301),(-14.163,1.301),(-14.143,1.252),(-14.146,1.25),(-14.172,1.283)],16.136,16.344,'paper',.0017)
    block('Bag_Join',-14.0989,-14.0967,16.257,16.27,1.05,1.184,'paper',.0007)
    # 交接面用三枚麦粒压印区分袋子的正面和侧褶，标志随纸袋一起移动。
    for i in range(3):
        z=1.077+.018*i
        for side in [-1,1]:
            def spot(y,h):
                return (-14.18+.081+.001*(h-1.029)/.162+.0005,y,h)
            cy=16.216+side*.011
            outline=[spot(cy-side*.009,z-.009),spot(cy-side*.007,z+.003),spot(cy+side*.011,z+.011),spot(cy+side*.007,z-.001)]
            loft('Bag_Grain',[outline,[(a+.0003,b,c) for a,b,c in outline]],'coffee')
    import pose
    pose.build()
