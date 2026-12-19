"""在试装版观察台按首次回读版相同的机位与次序重复开关试验，分开存证。"""
import bench,webchrome
from elements import *
def run():
    base=EV/'Kit'
    assert read(EV/'kit_web.json')['库摘要']==sha(base/'library.js')
    bench.EV=webchrome.EV=base
    bench.run()
    data=read(base/'bench.json')
    assert len(data['分组'])==6 and data['页面']==sha(base/'viewer.html')
    for group in data['分组']:
        for state in ['开','关']:
            assert group[state]['样本量']==48
            shots=group[state+'图']
            assert shots['err']==0 and shots['state']['ready']
    rec(EV/'kit_bench.json',data)
if __name__=='__main__':run()
