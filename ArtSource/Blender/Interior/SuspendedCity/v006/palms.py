"""原创手部。掌丘、四指和拇指分别放样，折口两侧受力，底面与侧褶采用不同握法。"""
from gesture import *

def hands(who,rig):
    group('Hands_'+who)
    mat='skin' if who=='Clerk' else 'tan'
    def fix(o):
        if bone=='Palm_Side':
            k=.00125 if o.name.startswith('Side_F1') else (.00321 if o.name.startswith('Side_F3') else 0)
            o.data.transform(Matrix.Translation(-Z*.036-Y*k))
        return bind(o,rig,bone)
    def palm(tag,pts,width,height,axis):
        rings=[]
        for j,pt in enumerate(pts):
            u=(V(pts[min(j+1,len(pts)-1)])-V(pts[max(j-1,0)])).normalized()
            v=(axis-u*axis.dot(u)).normalized()
            w=u.cross(v)
            rings.append([V(pt)+v*width[j]*cos(tau*k/20)+w*height[j]*sin(tau*k/20) for k in range(20)])
        fix(subdiv(loft(tag+'_Palm',rings,mat,0,True)))
    def finger(name,pts,r,up):
        # 指腹末节变圆，甲面朝掌背。两侧的骨节保留轻微粗细变化。
        a,b,c,t=map(V,pts)
        ext=(t-c).normalized()
        coords=[a,a.lerp(b,.35),a.lerp(b,.85),b,b.lerp(c,.5),c,c.lerp(t,.45),t-ext*r*.36,t,t+ext*r*.31]
        widths=[r*f for f in (1.11,1.07,1.01,1,.887,.87,.818,.796,.601,.25)]
        ob=sweep(name,coords,widths,mat,12,.94)
        fix(subdiv(ob))
        normal=(V(up)-ext*ext.dot(V(up))).normalized()
        side=normal.cross(ext)
        mid=t-ext*.008+normal*(r*.735)
        nail=[]
        for i in [-1,-.62,.55,1]:
            wide=r*(.45 if abs(i)==1 else .612)
            nail.append([mid+ext*(i*r*.59)+wide*side*cos(tau*k/10)+normal*r*.115*sin(tau*k/10) for k in range(10)])
        fix(subdiv(loft(name+'_Nail',nail,'nail',0,True)))
    if who=='Clerk':
        bone='Palm_Pinch'
        palm('Pinch',[(-14.344,16.302,1.384),HAND['Pinch'],(-14.269,16.268,1.427),(-14.222,16.271,1.425),(-14.20,16.278,1.418),(-14.192,16.28,1.415)],
             [.027,.032,.039,.043,.041,.036],[.025,.026,.022,.020,.017,.010],Y)
        bone='Index'
        for i,dy in enumerate([-.029,-.009,.010,.028]):
            y=16.279+dy
            z=(1.349,1.342,1.346,1.357)[i]
            r=(.010,.0102,.0094,.0085)[i]
            # X 方向随折唇斜率收窄，指尖轻压折口的东侧。
            finger('Pinch_F'+str(i),[(-14.211,y,1.42),(-14.1694,y-.004,1.405-i*.002),(-14.1531+(.001 if i==1 else 0),y-.008,1.381),(-14.1643+.41*(1.381-z)+r*.91,y-.008,z)],r,X)
        bone='Thumb'
        finger('Pinch_Thumb',[(-14.28,16.245,1.416),(-14.252,16.213,1.404),(-14.227,16.218,1.372),(-14.206,16.239,1.356)],.013,-X)
        bone='Palm_Rest'
        palm('Rest',[(-14.58,15.741,1.099),HAND['Rest'],(-14.518,15.756,1.071),(-14.475,15.754,1.05),(-14.459,15.753,1.046)],
            [.030,.033,.04,.042,.036],[.029,.027,.024,.021,.013],Y)
        for i in range(4):
            y=15.721+i*.02
            finger('Rest_F'+str(i),[(-14.477,y,1.052),(-14.437,y,1.036),(-14.419,y+.005,1.018),(-14.409+abs(1-i)*.009,y+.006,1.007)],.0097,Z)
        finger('Rest_Thumb',[(-14.518,15.78,1.073),(-14.512,15.807,1.054),(-14.495,15.818,1.036),(-14.471,15.816,1.023)],.013,Y)
    else:
        bone='Palm_Base'
        palm('Base',[(-13.987,16.289,1.059),HAND['Base'],(-14.052,16.271,1.05),(-14.081,16.267,1.056),(-14.108,16.261,1.061),(-14.115,16.26,1.062)],
             [.031,.035,.041,.046,.041,.037],[.028,.025,.024,.023,.019,.013],Y)
        for i,dy in enumerate([-.03,-.01,.01,.03]):
            y=16.262+dy
            r=(.0099,.0102,.0098,.0087)[i]
            finger('Base_F'+str(i),[(-14.093,y,1.063),(-14.13,y-.003,1.067),(-14.162,y-.006,1.0704),(-14.193+abs(1-i)*.009,y-.01,1.08057-r*.737)],r,-Z)
        finger('Base_Thumb',[(-14.041,16.289,1.062),(-14.052,16.319,1.076),(-14.076,16.32,1.094),(-14.089,16.31,1.124)],.013,Y)
        bone='Palm_Side'
        palm('Side',[(-13.993,16.096,1.178),HAND['Side'],(-14.057,16.111,1.189),(-14.084,16.109,1.194),(-14.112,16.109,1.193),(-14.114,16.110,1.194)],
             [.03,.033,.039,.045,.041,.038],[.029,.027,.024,.021,.019,.015],Z)
        for i,dz in enumerate([.03,.01,-.01,-.03]):
            z=1.193+dz
            r=(.0097,.0101,.0096,.0088)[i]
            finger('Side_F'+str(i),[(-14.097,16.111,z),(-14.129,16.1251,z+.005),(-14.161,16.1326,z+.006),(-14.189+abs(1-i)*.009,16.1477,z+.009)],r,-Y)
        finger('Side_Thumb',[(-14.061,16.123,1.215),(-14.068,16.147,1.233),(-14.079,16.178,1.235),(-14.0917,16.201,1.239)],.0128,X)