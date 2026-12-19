"""西侧近街。首件支承在原楼板，门窗和压脚顺着两道原斜肋收边。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from living import *

def reading_room(c):
    with c.shift(.56,.016,.708):
        suite(c,'Library',5.299)
        c.part('Library_Box')
        planter(c,.532,2.673,.002,1.972,.561,.426,1,'Sage',1.1)
    c.part('Library_Drip')
    c.box('Basalt',-.46,.81,.039,5.27,3.974,4.419,.093)
    c.box('Titanium',.783,.897,.079,5.225,4.141,4.29,.028)
    c.box('Bronze',.792,.904,.23,5.038,4.116,4.166)
    c.box('Bone',-.323,.664,3.76,5.358,.063,.732,.051)

def create(label,folder):
    fresh(label)
    west=Cell('WestBay',(-23.86,26.805,0.))
    reading_room(west)
    if label=='TestWest':
        package(label,'TW',[west],folder)
        return
    from west_finish import complete
    complete(label,folder,west)
if __name__=='__main__':create(*sys.argv[sys.argv.index('--')+1:])
