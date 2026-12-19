"""将检查着色器和交互脚本内联到可双击打开的离线网页，归档库不嵌入源码。"""
from elements import *
def build(name):
    s=(SRC/'viewer.html').read_text('utf8')
    for script in ['shader.js','viewer.js']:
        data=(SRC/script).read_text('utf8')
        marker='<script src="'+script+'"></script>'
        assert s.count(marker)==1
        s=s.replace(marker,'<script>\n'+data+'\n</script>')
    target=EV/(name+'.html')
    if target.exists():raise FileExistsError(target)
    with target.open('x',encoding='utf8')as f:f.write(s)
if __name__=='__main__':build(sys.argv[1])
