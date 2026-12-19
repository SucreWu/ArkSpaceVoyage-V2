"""读取 v008 试装压缩包里的首级网格与内嵌纹理，按内容和采样语义共用贴图。"""
from buffer import *
def parse(path):
    raw=path.read_bytes()
    magic,version,length,size,tag=struct.unpack_from('<5I',raw)
    assert (magic,version,length,tag)==(0x46546c67,2,len(raw),0x4e4f534a)
    j=json.loads(raw[20:20+size])
    b=memoryview(raw)[28+size:]
    def view(i):
        v=j['bufferViews'][i]
        start=v.get('byteOffset',0)
        assert 'byteStride' not in v
        return b[start:start+v['byteLength']]
    def attr(i):
        a=j['accessors'][i]
        n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        typ={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        data=np.frombuffer(view(a['bufferView']),typ,count=n*a['count'],offset=a.get('byteOffset',0))
        if a.get('normalized'):data=data/float(np.iinfo(data.dtype).max)
        return data.reshape((-1,n))
    return j,attr,view

def xyz(vec):
    return vec[:,[2,0,1]]*[-1.,1.,1.]

def add_texture(ref,kind):
    source=doc['textures'][ref['index']]['source']
    data=blob(doc['images'][source]['bufferView'])
    assert bytes(data[:4])==b'\x89PNG'
    key=hashlib.sha256(data).hexdigest()
    tex='T_'+kind+'_'+key[:12]
    if tex not in textures:
        (TEX/(tex+'.png')).write_bytes(data)
        textures[tex]=dict(kind=kind,sha256=key,size=struct.unpack_from('>II',data,16))
    return dict(name=tex,uv=ref.get('texCoord',0))

models=read(KIT/'instances.json')
textures={}
materials={}
out={}
water={}
for info in models['models']:
    name=info['mesh']
    path=KIT/'Meshes'/(name+'.glb')
    doc,attr,blob=parse(path)
    assert len(doc['meshes'])==1 and not doc.get('animations') and not doc.get('skins')
    groups=[]
    for sub in doc['meshes'][0]['primitives']:
        m=doc['materials'][sub['material']]
        tag=m['name']
        pbr=m['pbrMetallicRoughness']
        props=dict(kind=tag.split('_')[-1],double=m.get('doubleSided',False),alpha=m.get('alphaMode','OPAQUE'),
            cutoff=m.get('alphaCutoff',.5),factor=pbr.get('baseColorFactor',[1.]*4))
        for key,mp,sem in [('baseColorTexture',pbr,'Base'),('metallicRoughnessTexture',pbr,'ORM'),('normalTexture',m,'Normal')]:
            if key in mp:props[sem]=add_texture(mp[key],sem)
        materials[tag]=props
        a={k:attr(v) for k,v in sub['attributes'].items()}
        arr=attr(sub['indices']).reshape(-1,3)
        pos=xyz(a['POSITION'])*100.
        norm=xyz(a['NORMAL'])
        tangent=np.column_stack([xyz(a['TANGENT']),a['TANGENT'][:,3]])
        col=a['COLOR_0']
        uv=[a['TEXCOORD_0'],a['TEXCOORD_1']]
        # 源 +V 法线绿通道由 UE 纹理导入器翻转，切线符号沿用试装包写入值。
        v=section(pos,norm,tangent,uv,col)
        if props['kind']=='W2':water[name]=v
        groups.append((tag,v,arr))
    out[info['id']]=dict(emit(name,groups),source=path.name,sourceSha256=sha(path))
instances=[]
for inst in models['instances']:
    k=inst['model']
    src=out[k]
    instances.append(dict(id=inst['id'],mesh=src['mesh'],pos=street(inst['translation']),yaw=-inst['angleZ'],
        group='Gauge' if k=='Measure' else ('Wave' if k.startswith('Wave') else k)))
tri=sum(sum(part['triangles'] for part in out[i['model']]['parts']) for i in models['instances'] if i['model']!='Measure')
assert tri==89206 and len(instances)==26 and len(out)==21
for name,v in water.items():
    np.save(SRC/(name+'.npy'),v,allow_pickle=False)
write(SRC/'kit_index.json',dict(models=out,instances=instances,materials=materials,textures=textures,triangles=tri))
write(SURVEY/'views.json',dict(views=[dict(id=v['id'],eye=street(v['eye']),yaw=v['yaw'],pitch=v['pitch']) for v in read(KIT/'cameras.json')['views']],
    phase=read(KIT/'seam.json')['插值系数']))
print('首级三角面',tri,'材质',len(materials),'去重纹理',len(textures))
print({k:v for k,v in materials.items() if k in ['M_SC_Arbor_Foliage','M_SC_Kiosk_Frame_Glass','M_SC_Wave_Near_W2']})
