"""把试装母版与四份原图摘要分开登记，兼容 Windows 的大小写不敏感路径。"""
from inventory import fixed
from elements import *
from PIL import Image
def finish():
    master=SRC/'SC_Service.blend'
    info=read(EV/'service.json')
    reopened=read(EV/'ServiceRead.json')['记录']['v008/SC_Service']
    assert reopened['可见交换件']==24 and reopened['可见首级面数']==89206
    assert not any(reopened['资源'][r]for r in ('外链库','外部图像','未找到路径'))
    assert sha(master)==info['装配']==read(EV/'mcp_service.json')['摘要']==reopened['摘要']
    assert info['输入']==read(EV/'pane.json')['装配']
    assert info['试拍']==sha(EV/'SoftTrial.json')
    assert info['控制']==read(EV/'SoftTrial.json')['改动']
    shots=[]
    for k in 'GHBD':
        note=EV/'Service'/(k+'.json')
        row=read(note)
        png=note.with_suffix('.png')
        assert row['镜头']==k and row['横向像素']==1920 and row['采样']==8
        assert row['输入']==info['装配'] and sha(png)==row['摘要']
        with Image.open(png)as im:
            assert im.size==(1920,1080)
            im.verify()
        shots.append(row)
    fixed(EV/'ServiceViews.json',shots)
    print('已独立核对四幅装配原图，逐幅记录与母版对应。')
if __name__=='__main__':finish()
