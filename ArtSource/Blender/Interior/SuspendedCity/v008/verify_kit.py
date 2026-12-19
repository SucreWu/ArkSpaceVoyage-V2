"""解压后在任意目录执行此脚本。只读核验清单、GLB 文件头、文件长度和离线库解码结果。"""
import base64,gzip,hashlib,json,struct
from pathlib import Path
def digest(b):
    return hashlib.sha256(b).hexdigest()
def require(cond,name):
    if not cond:raise ValueError('检查未通过 '+name)
def verify(folder):
    base=Path(folder).resolve(strict=True)
    index=json.loads((base/'manifest.json').read_text('utf8'))
    paths=set()
    for item in index['files']:
        p=(base/item['uri']).resolve(strict=True)
        p.relative_to(base)
        data=p.read_bytes()
        require(p not in paths and len(data)==item['bytes'] and digest(data)==item['sha256'],item['uri'])
        paths.add(p)
        if p.suffix=='.glb':
            header=struct.unpack_from('<4sII',data)
            require(header==(b'glTF',2,len(data)),item['uri'])
    catalog=json.loads((base/'instances.json').read_text('utf8'))
    page=json.loads((base/'library.js').read_text('utf8').split('window.D07_LIBRARY=',1)[1])
    samples=json.loads((base/'seam.json').read_text('utf8'))
    require(catalog['models']==page['models']and catalog['instances']==page['instances'],'实例表')
    require(samples['插值系数']==page['coefficients']and len(page['coefficients'])==288,'主浪相位表')
    raw=(base/'lights.json').read_bytes()
    old_lights={q['id']:q for q in json.loads(raw)['luminaires']}
    service=json.loads((base/'service_lights.json').read_text('utf8'))
    require(digest(raw)==service['baseline'] and len(old_lights)==len(service['luminaires'])==40,'复拍灯表')
    controls=service['control']['调整前后']
    require(set(controls)=={'Bread','Case_Lamp_1','Case_Lamp_2'},'受控柜灯')
    for light in service['luminaires']:
        k=light['id']
        old=old_lights[k]
        require(old['energy']==light['baseEnergy'] and old['matrix']==light['matrix'],k)
        if k in controls:
            require(controls[k]==[old['energy'],light['energy']] and abs(light['energy']/old['energy']-.085)<1.e-6,k)
            require(light['shape']=='RECTANGLE'and [round(t,3)for t in light['axesM']]==[1.431,.023],k)
        else:require(old['energy']==light['energy'],k)
    require(len(json.loads((base/'anchors.json').read_text('utf8'))['hostVertexIds'])==410,'外沿接点')
    known=set()
    for m in catalog['models']:
        for lod in m['lod']:
            key=lod['sha256']
            file=base/lod['uri']
            require(file in paths and file.with_suffix('.json')in paths,lod['uri'])
            require(digest(file.read_bytes())==key==digest(gzip.decompress(base64.b64decode(page['files'][key],validate=True))),lod['uri'])
            known.add(key)
    require(len(known)==61 and known==set(page['files']),'原型集合')
    print('已核对',len(paths),'个文件，',len(known),'份 GLB 与观察台内嵌原件一致。')
    return len(paths)
if __name__=='__main__':verify(Path(__file__).resolve().parent)
