"""建立不对称台尺、1 米立方体、带门向斜撑和颜色法线试片的交换基准。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
def ruler():
    b=Bundle('Measure','标尺',(0,0,0),'L 长边朝 +Y、短边朝 +X，1 米正方体，外开方向与 RGB 试片。','仅标定，不接管通行',instances=[item('Ref_Base',(0,0,0),0,'标定'),item('Ref_Left',(9,0,0),90,'标定')])
    box(b,'Ruler_X',(0,0,0),(2.0,.128,.092),'ruby')
    box(b,'Ruler_Y',(0,.128,0),(.128,4,.092),'grass')
    box(b,'Ruler_Z',(0,0,.092),(.128,.128,1.7),'indigo')
    box(b,'Cube',(1,1,0),(2,2,1),'pearl')
    for i in range(1,5):box(b,'Step_'+str(i),(.128,i-.036,0),(.24,i,.071),'axis')
    box(b,'DoorFoot_L',(.76,3.14,0),(.89,3.39,2.15),'jet')
    box(b,'DoorFoot_R',(2.09,3.14,0),(2.22,3.39,2.15),'jet')
    box(b,'Gate',(.76,3.14,2.15),(2.22,3.39,2.34),'pearl')
    box(b,'FixedSill',(2.22,3.14,.89),(2.82,3.39,1.02),'axis')
    box(b,'Top',(2.22,3.14,2.15),(2.82,3.39,2.34),'pearl')
    box(b,'Blind',(2.82,3.14,.89),(2.92,3.39,2.34),'jet')
    # 斜向门扇以左铰轴为基准，开向 −Y。
    a=np.array([.89,3.148,.014])
    u=np.array([.48,-.864,0]);v=np.array([.068,.038,0])
    p=[a,a+u,a+u+v,a+v]
    b.add('DoorDirection',p+[v0+[0,0,2.13] for v0 in p],[(0,2,1),(0,3,2),(4,5,6),(4,6,7)]+[(t,(t+1)%4,4+t)for t in range(4)]+[((t+1)%4,4+(t+1)%4,4+t)for t in range(4)],'axis')
    for i,c in enumerate(['ruby','grass','indigo']):
        x=2.33+i*.251
        box(b,'Channel_'+str(i),(x,1.061,.15),(x+.236,1.131,.51),c)
    # 在真实曲面旁放切线空间的凸点对照，前表面正对 −Y。
    box(b,'NormalPlate',(2.337,1.063,.517),(3.068,1.13,1.248),'test')
    lathe(b,'RaisedReference',(3.309,1.03,.858),[(.02,-.102),(.071,-.088),(.136,-.061),(.179,-.014),(.192,.017),(.191,.07)],24,'pearl',1)
    return b
if __name__=='__main__':
    base=SRC/sys.argv[-1]
    base.mkdir(exist_ok=False)
    print('米制标尺三角面',ruler().save(base,0))