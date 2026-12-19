"""用装配包中真实的 GLB 重建同一个离线观察台，并复用全套交互与截图检查。"""
import pack_viewer,web_audit,webchrome
from elements import *
folder=EV/'Kit'
def build():
    pack_viewer.BIN=folder
    pack_viewer.EV=folder
    data=read(EV/'kit_seam.json')
    assert data['比较次数']==264384 and data['插值系数']==read(EV/'seam.json')['插值系数']
    with (folder/'seam.json').open('xb')as f:f.write((EV/'kit_seam.json').read_bytes())
    pack_viewer.run()
    page=(EV/'viewer.html').read_text('utf8')
    page=page.replace('交换件观察台','试装包观察台').replace('返回评审页','返回试装说明').replace('D07　/　05　·　V008','D07　/　05　·　V008　/　接边与柜罩复核')
    with (folder/'viewer.html').open('x',encoding='utf8')as f:f.write(page)
def test(name):
    web_audit.EV=webchrome.EV=web_audit.BIN=folder
    web_audit.audit('viewer',name)
    result=read(folder/(name+'.json'))
    assert not result['错误']
    rec(EV/'kit_web.json',result)
if __name__=='__main__':
    if sys.argv[1]=='build':build()
    else:test(sys.argv[1])
