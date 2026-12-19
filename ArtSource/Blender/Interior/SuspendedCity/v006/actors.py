"""两名成年角色。服装轮廓按受力位置设计，后续可在骨骼或控制截面上继续修改。"""
from gesture import *
import palms
def fabrics():
    for key,col,r,m in [
        ('skin',(.656,.349,.213),.48,0),('tan',(.445,.193,.099),.52,0),('nail',(.731,.424,.323),.31,0),
        ('hair',(.037,.017,.013),.41,0),('umber',(.086,.033,.018),.39,0),('raven',(.012,.015,.023),.41,0),
        ('hairHi',(.04,.045,.054),.37,0),('eye',(.68,.60,.49),.38,0),('lips',(.408,.103,.079),.50,0),
        ('lid',(.18,.056,.038),.55,0),('ivory',(.737,.619,.447),.76,0),('seam',(.535,.387,.234),.71,0),
        ('leather',(.153,.062,.026),.46,0),('russet',(.316,.113,.037),.58,0),('sole',(.048,.038,.035),.67,0),
        ('suit',(.041,.094,.139),.64,0),('twill',(.026,.055,.078),.8,0),('piping',(.092,.181,.188),.64,0),
        ('canvas',(.206,.269,.207),.73,0),('strap',(.077,.097,.092),.73,0),('suede',(.167,.121,.084),.73,0)]:
        p=material(key,col,r,m)
        if key in ('skin','tan'):
            p.inputs['Subsurface Weight'].default_value=.09
            p.inputs['Subsurface Scale'].default_value=.012

def build(who,high=False):
    rigging,j=rig(who,high)
    palms.hands(who,rigging)
    import portrait,clothes
    clothes.build(who,rigging,j)
    portrait.build(who,rigging,j)