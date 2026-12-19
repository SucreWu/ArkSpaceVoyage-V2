"""把归档 GLB 的原始字节随本地查看器一起带走，离线 file 协议下不请求远端服务。"""
from elements import *
import gzip,base64
def packed(p):
    return base64.b64encode(gzip.compress(p.read_bytes(),compresslevel=5,mtime=0)).decode('ascii')
def run():
    meta=read(BIN/'instances.json')
    cameras=read(BIN/'cameras.json')
    table=read(EV/'seam.json')
    data={}
    for model in meta['models']:
        for x in model['lod']:
            p=BIN/x['uri']
            h=sha(p)
            assert h==x['sha256']
            data[h]=packed(p)
    assert len(data)==61
    d={'instances':meta['instances'],'models':meta['models'],'cameras':cameras['views'],'coefficients':table['插值系数'],'files':data}
    out=EV/'library.js'
    with out.open('x',encoding='utf8')as f:
        f.write('// 离线库。字节先用 gzip 压缩再转成可直接读取的文本。每份加载前还原校验。\n')
        f.write('window.D07_LIBRARY=')
        json.dump(d,f,ensure_ascii=False,separators=(',',':'))
    print('离线库',len(data),'份',out.stat().st_size,'字节',flush=True)
if __name__=='__main__':run()
