"""生成同一套舱壁、设备和刻度的材质原料与信号图集。图集通道交由 ArmorPaint 按 UE 预设转换。"""
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ART = Path(os.environ["ROOM_ART"])
PAINT = ART / "Paint"
PAINT.mkdir(exist_ok=True)
# 每一格代表具有真实粗糙度的材料。发光表面的倍率与坐标在模型中单独传递。
FINISH = [
    ("bone","ddd9ce",.37,.10), ("shell","adb6b9",.39,.21), ("titan","68757c",.32,.62), ("dark","333e48",.40,.45),
    ("rubber","141c25",.66,.02), ("marine","1d5356",.35,.31), ("brass","d49450",.25,.84), ("floor","505966",.48,.24),
    ("glass","092332",.19,.48), ("pad","85c4b7",.69,.01), ("saffron","e47738",.53,.06), ("leather","4a3835",.58,.10),
    ("wood","af7549",.58,.02), ("slab","b1a692",.44,.08), ("black","0a141e",.28,.28), ("jade","275c4a",.35,.17),
    ("ice","52edff",.22,.25), ("ivory","fff0cc",.23,.2), ("sun","ffad4e",.23,.2), ("mint","53ffbe",.23,.2),
    ("blue","5aaaff",.22,.27), ("violet","b878fc",.25,.2), ("rose","f17660",.24,.2), ("white","e2f3ff",.20,.15),
    ("denim","24425c",.57,.1), ("grip","29323b",.83,.00), ("steel","a9bdc6",.27,.81), ("copper","b66d42",.26,.76),
    ("edge","e9e6dd",.25,.29), ("foam","d2e4de",.65,.04), ("mat","bcb59e",.66,.01), ("shield","203348",.21,.6)
]


def finish():
    rng = np.random.default_rng(41)
    h,w = 256,128
    tex = np.zeros((1024,1024,7),np.float32)
    y,x = np.mgrid[:h,:w]
    for i,(name,pigment,r,m) in enumerate(FINISH):
        color = np.array(list(bytes.fromhex(pigment)),dtype=float)
        grain = rng.normal(0,1,(h,w))
        brushed = rng.normal(0,1,(h,1))
        fiber = np.sin(.6*y+.46*np.sin(x*.17+y*.03)+.34*np.cos(x*.11)) + .6*np.cos(.23*y+.7*np.cos(.086*x))
        dist = np.minimum.reduce((x,y,w-1-x,h-1-y))
        a = np.clip(dist/5.,0,1)
        noise = grain*.013 + m*brushed*.042
        if name=='wood':
            noise += fiber*.075 + brushed*.055
        if name in ('leather','grip','floor','pad'):
            noise += .024*np.cos(x*.91)*np.sin(y*.74)+.015*grain
        if name=='slab':
            noise += .028*np.sin(x*.08+y*.06+np.sin(y*.1)*.7)
        if 16<=i<24:
            noise *= .1
        grad = np.gradient(noise*.50)
        pos = tex[i//8*h:i//8*h+h,i%8*w:i%8*w+w]
        pos[:,:,:3] = (1+noise*a)[:,:,None]*color
        pos[:,:,3] = 127-np.clip(grad[1]*135,-54,54)
        pos[:,:,4] = 127+np.clip(grad[0]*135,-54,54)
        pos[:,:,5] = 255*(r+noise*.9)
        pos[:,:,6] = 255*m
    v = np.clip(tex,0,255).astype("uint8")
    for name,arr in {"base":v[:,:,:3],"roughness":v[:,:,5],"metallic":v[:,:,6],"occlusion":np.full((1024,1024),255,np.uint8),
                     "normal":np.dstack((v[:,:,3:5],np.full((1024,1024),255,np.uint8)))}.items():
        Image.fromarray(arr).save(PAINT/(name+".png"))
    (ART/"色板.json").write_text(json.dumps([e[0] for e in FINISH]),encoding="utf8")


def screens():
    # 屏幕与标示由共用矢量坐标生成。字块固定在舱门和墙内，避免场景中的大号三维控件。
    h=256
    w=512
    rng=np.random.default_rng(9)
    block=Image.new("RGB",(w*2,h*4),"#051522")
    font=ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc",68)
    small=ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc",26)
    c,m,o,g,b,j="#70f6ff","#78ffc5","#ffb661","#1f7485","#123742","#e6e7cc"
    def series(points,col,width=2):
        draw.line(points,fill=col,width=width,joint="curve")
    def ring(x,y,r,col,width=2,end=360,start=0):
        draw.arc((x-r,y-r,x+r,y+r),start,end,fill=col,width=width)
    def arrow(x,y,ang,col):
        pts=[(x+math.cos(ang+i)*r,y+math.sin(ang+i)*r) for i,r in ((0,12),(2.35,10),(math.pi,3),(-2.35,10))]
        draw.polygon(pts,col)
    def wave(y,phase,col):
        series([(x,y+math.sin((x+phase)*.047)*(5+24*math.sin(x*.024))) for x in range(26,303)],col)
    def diagnostics():
        # 这三个机位直接采样最终装配网格，避免诊断台沿用旧轮廓。
        views=json.loads((ART/"检修台投影.json").read_text(encoding="utf8"))
        palette={"1":"#123a47","2":"#165167","3":"#24acc4","4":c,"5":o}
        for x,rows in zip((25,153,260),views):
            for i,row in enumerate(rows):
                for j,key in enumerate(row):
                    if key in palette:
                        draw.point((x+j,29+i),palette[key])
            series([(x+28,229),(x+85,229)],g,2)
            series([(x+53,229),(x+59,229)],c,2)
    for i in range(8):
        img=Image.new("RGB",(w,h),"#061626")
        draw=ImageDraw.Draw(img)
        if i<6:
            for x in range(16,w-10,24):
                series([(x,12),(x,h-14)],b,1)
            for y in range(16,h-15,24):
                series([(12,y),(w-15,y)],b,1)
            draw.rounded_rectangle((10,9,w-10,h-10),14,outline=g,width=2)
            for x in (25,383):
                series([(x,14),(x+91,14)],c,3)
        if i==0:
            diagnostics()
            for n in range(3):
                z=57+n*70
                ring(434,z,26,g,4)
                ring(434,z,26,c,5,211+n*38)
                ring(434,z,19,o,2,325,212+n*32)
        elif i==1:
            # 生理监测的符号图形
            # 曲线截面与主干分叉构成断层心脏示意。
            for k in range(33):
                t=k/32
                y=85+126*t
                x=123-7*math.sin(4*t)+35*t
                rx=59*max(.05,1-t*t)**.53+11*math.sin(6*t)
                pts=[(x+rx*math.cos(a),y+14*math.sin(a)+math.cos(a)*(12*t-12)) for a in np.arange(0,6.42,.14)]
                series(pts,c if k%7==0 else g,1 if k%7 else 2)
            for k in range(6):
                series([(85+11*k+14*math.sin(u/32+k*.18)+u*.34,u+83) for u in range(124)],m,1)
            for dx in (-3,2,8):
                series([(99+dx,95),(103+dx,62),(116+dx,47),(141+dx,47),(156+dx,57),(155+dx,82)],c)
                series([(140+dx,102),(158+dx,75),(197+dx,65)],c)
                series([(91+dx,84),(76+dx,68),(71+dx,47)],c)
            for x in (116,129,141):
                series([(x,46),(x-4,29)],c,4)
            for x in (40,204):
                series([(x,124),(x+12,124)],c)
            series([(42,134),(213,134)],m,1)
            for n in range(3):
                u=254+n*74
                series([(u,70),(u+19,70),(u+27,59),(u+35,86),(u+42,33),(u+48,76),(u+57,66),(u+74,70)],c,3)
                y=122+n*38
                draw.rounded_rectangle((248,y,472,y+14),7,outline=g,width=2)
                draw.rounded_rectangle((248,y,442-n*36,y+14),7,fill=[c,m,o][n])
        elif i==2:
            for k in range(7):
                wave(118+k*5,k*12,g if k not in (0,4) else c)
            for a in range(0,360,5):
                ring(400,124,74,o if a<257 else g,10,a+3,a)
            ring(400,124,51,o,4,300,45)
            ring(400,124,40,g)
            for x in range(36,288,9):
                series([(x,217),(x,214-int(8*math.sin(.052*x)+14))],c if x<212 else g,4)
        elif i in (3,4):
            for k in range(108):
                x,y=rng.integers([18,22],[493,233])
                draw.ellipse((x-1,y-1,x+1,y+1),g if k%7 else j)
            for rad in (38,78,124,190):
                draw.ellipse((254-rad,131-rad*.49,254+rad,131+rad*.49),outline=g if i==3 else o,width=1)
            ring(254,131,12,c,3)
            for n in range(3):
                series([(x,131+(n-1)*.29*(x-241)+math.sin(x*.013+n)*22) for x in range(25,482)],(c,g,o)[n])
            for x,y,a,z in [(69,78,.1,c),(109,100,.1,c),(104,161,.3,c),(387,72,2.9,o),(420,111,2.9,o),(357,157,3.1,o)]:
                arrow(x,y,a,z)
        elif i==5:
            for n in range(6):
                x,y=98+158*(n%3),72+108*(n//3)
                draw.rounded_rectangle((x-58,y-42,x+58,y+42),10,outline=g,width=3)
                if n==0:
                    draw.ellipse((x-26,y-17,x-1,y+1),outline=m,width=3)
                    draw.ellipse((x+1,y-25,x+24,y-6),outline=m,width=3)
                    series([(x-19,y-12),(x,y+1),(x+17,y-18)],m)
                    series([(x,y),(x,y+20)],m,3)
                    series([(x-19,y+20),(x+20,y+20)],m,3)
                elif n==1:
                    series([(x,y-24),(x+14,y-5),(x+17,y+8),(x+12,y+18),(x,y+23),
                            (x-12,y+18),(x-17,y+8),(x-14,y-5),(x,y-24)],m,3)
                    series([(x-9,y+6),(x-6,y+11),(x+1,y+13)],m)
                elif n==2:
                    for row in range(3):
                        z=y+row*13-13
                        series([(x-27+row*6,z),(x+11+row*4,z)],m,3)
                        ring(x+11+row*4,z-5,6,m,2,91,187)
                elif n==3:
                    ring(x,y+13,9,m,3)
                    draw.rounded_rectangle((x-5,y-23,x+5,y+8),5,outline=m,width=3)
                    for k in range(4):
                        series([(x+10,y-k*6),(x+17,y-k*6)],m)
                elif n==4:
                    for row in range(3):
                        series([(x+k,y+13*row-12+math.sin(.22*k)*4) for k in range(-28,29)],m,3)
                else:
                    for k in range(0,360,45):
                        ring(x,y,25,m,5,k+36,k)
                    ring(x,y,14,m,3)
                    ring(x,y,5,m,3)
                series([(x-34,y+30),(x+21+(n%4)*3,y+30)],g)
                if n%3<2:series([(x+58,y),(x+100,y)],m,3)
                if n<3:series([(x,y+42),(x,y+66)],g,3)
        else:
            for n,(a,z) in enumerate([("D08","生态室"),("↑↓","悬海城")] if i==6 else [("D08","值班室"),("D07","客梯")]):
                top=128*n
                draw.rectangle((6,top+6,505,top+121),fill="#0d2627")
                draw.polygon([(16,top+16),(182,top+16),(163,top+111),(16,top+111)],m)
                draw.text((96,top+58),a,fill="#082426",font=font,anchor="mm")
                draw.text((317,top+58),z,fill=j,font=font,anchor="mm")
                if n==0 and i==6:
                    draw.ellipse((440,top+46,461,top+62),m)
                    draw.ellipse((462,top+32,483,top+53),m)
                    series([(451,top+57),(464,top+63),(475,top+43)],m,5)
                    series([(463,top+55),(463,top+87)],m,5)
                    series([(445,top+87),(482,top+87)],m,5)
        block.paste(img,(i%2*w,i//2*h))
    block.save(ART/"T_RoomSignals.png")


if __name__=="__main__":
    finish()
    screens()
