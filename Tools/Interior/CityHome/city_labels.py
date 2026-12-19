"""将舰内原生文字和几何导向符号排到同一张 1K 门牌字表。只读取工程已用的引擎字体。"""
from pathlib import Path
import os

from PIL import Image, ImageDraw, ImageFont


FONTS = Path(os.environ["UE_ROOT"]) / "Engine/Content/Slate/Fonts"
OUT = Path(__file__).resolve().parents[3] / "ArtSource/Blender/Interior/v019_Tide/Signs"
INK = "#142a2d"
BONE = "#ffeed0"
MINT = "#80e4b6"
GLACIER = "#94d9ea"
GOLD = "#f2bb7a"
ATLAS = Image.new("RGB", (1024, 1024), "#17282b")
PEN = ImageDraw.Draw(ATLAS)


def label(x, y, text, size, tone, chinese=True):
    face = "DroidSansFallback.ttf" if chinese else "Roboto-Bold.ttf"
    font = ImageFont.truetype(str(FONTS / face), size)
    stroke = 2 if chinese else 0
    left, top, right, bottom = font.getbbox(text, stroke_width=stroke)
    pos = (round(x-(left+right)/2), round(y-(top+bottom)/2))
    PEN.text(pos, text, fill=tone, font=font, stroke_width=stroke)
    return right-left


def sign(index, code, caption, tone):
    # 每块可见区 1008×168，四周留出深色隔离带。编号与汉字并列，亦可仅凭文字区分。
    y = index*200 + 100
    PEN.rectangle((8, y-84, 1015, y+83), fill="#132528")
    PEN.rectangle((15, y-77, 1008, y+76), fill="#20373a")
    PEN.polygon([(16,y-76), (357,y-76), (327,y+75), (16,y+75)], fill=tone)
    assert label(177, y, code, 136, INK, False) <= 305
    if len(caption) > 3:
        assert label(609, y, caption, 94, BONE) <= 485
    else:
        for n, char in enumerate(caption):
            assert label(444+148*n, y, char, 122, BONE) <= 138
    # 识别符分别采用萌芽、机甲面罩与住宅的正投影轮廓。
    x = 925
    if index == 0:
        PEN.line((x, y+48, x, y-9), fill=tone, width=11)
        PEN.polygon([(x,y+21),(x-32,y+19),(x-52,y-2),(x-55,y-29),(x-24,y-24),(x-7,y-7)], fill=tone)
        PEN.polygon([(x-1,y+1),(x+2,y-31),(x+22,y-49),(x+54,y-54),(x+49,y-23),(x+28,y-4)], fill=tone)
        PEN.line((x-34,y+47,x+35,y+47), fill=tone, width=10)
    elif index == 1:
        PEN.polygon([(x-53,y-22),(x-29,y-52),(x+29,y-52),(x+53,y-22),
                     (x+44,y+25),(x+17,y+53),(x-17,y+53),(x-44,y+25)], fill=tone)
        PEN.line([(x-52,y-16),(x,y+10),(x+52,y-16)], fill=INK, width=15, joint="curve")
        PEN.rectangle((x-9,y+31,x+9,y+53), fill=INK)
    else:
        PEN.polygon([(x-50,y-7),(x,y-51),(x+50,y-7),(x+50,y+46),(x-50,y+46)], fill=tone)
        PEN.rectangle((x-13,y+1,x+13,y+46), fill=INK)


def transfer(index, tone, start, end):
    y = index*200 + 100
    PEN.rectangle((10, y-79, 1013, y+78), fill=INK)
    PEN.rectangle((20, y-72, 34, y+71), fill=tone)
    PEN.rectangle((989, y-72, 1003, y+71), fill=tone)
    label(252, y, start, 109, BONE)
    label(772, y, end, 109, BONE)
    PEN.line((462,y,539,y), fill=tone, width=15)
    PEN.polygon([(520,y-39),(520,y+39),(568,y)], fill=tone)


def lab_door():
    # 同一行的两块独立牌面对应客梯内门的横幅和大号字区，留出缩略图隔离带。
    PEN.rectangle((8, 850, 607, 949), fill=INK)
    for x in (18, 590):
        PEN.rectangle((x, 861, x+7, 938), fill=GLACIER)
    label(308, 900, "机甲实验室", 76, BONE)
    PEN.rectangle((624, 818, 1015, 981), fill="#0b1c21")
    PEN.rectangle((632, 825, 1007, 974), fill="#20373a")
    label(820, 900, "LAB", 145, GLACIER, False)


if __name__ == "__main__":
    sign(0, "D08", "生态室", MINT)
    sign(1, "LAB", "机甲实验室", GLACIER)
    sign(2, "D07", "个人舱", GOLD)
    transfer(3, MINT, "值班室", "生态室")
    lab_door()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "T_CityWayfinding.png"
    ATLAS.save(target, format="PNG")
    print("悬海城门牌排版完成", target)
