"""装配一原型一个 GLB。颜色图、数据图、法线图自包含，LOD 独立加载，默认场景不叠放。"""
from elements import *
from atlas import prepare
def write_glb(tgt,meta,surfaces,textures):
    name=meta['mesh']
    level=meta['lod']
    stats=meta['charts']
    head={'asset':{'version':'2.0','generator':'ArkSpaceVoyage / D07 v008'},'scene':0,'scenes':[{'nodes':[0],'name':name}],'nodes':[{'mesh':0,'name':name,'extras':{'lod':level,'source':'D07_SC_Light','assembly':meta['origin']}}],'meshes':[{'name':name,'primitives':[]}],'bufferViews':[],'accessors':[],'materials':[]}
    payload=bytearray()
    def append(raw,**extra):
        payload.extend(b'\0'*(-len(payload)%4))
        i=len(head['bufferViews'])
        head['bufferViews'].append(dict(buffer=0,byteOffset=len(payload),byteLength=len(raw),**extra))
        payload.extend(raw)
        return i
    def accessor(values,tag):
        inds=tag=='indices'
        arr=values.copy()
        if tag in ['POSITION','NORMAL']:arr=gl(arr)
        if tag=='TANGENT':arr[:,:3]=gl(arr[:,:3])
        if tag in ['TEXCOORD_0','TEXCOORD_1']:arr[:,1]=1-arr[:,1]
        if inds:
            dtype='<u2' if int(arr.max())<65535 else '<u4'
            arr=arr.flatten().astype(dtype)
            component=5123 if dtype=='<u2' else 5125
        else:
            arr=arr.astype('<f4')
            component=5126
        view=append(arr.tobytes(),target=34963 if inds else 34962)
        acc=dict(bufferView=view,componentType=component,count=len(arr),type='SCALAR' if inds else 'VEC'+str(arr.shape[1]))
        if tag=='POSITION':acc['min'],acc['max']=limits(arr)
        idx=len(head['accessors'])
        head['accessors'].append(acc)
        return idx
    if textures:
        head['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497),dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071)]
        head['textures']=[]
        head['images']=[]
        for i,(path,data) in enumerate(textures):
            view=append(data)
            head['images'].append({'name':path.stem,'mimeType':'image/png','bufferView':view})
            head['textures'].append({'source':i,'sampler':0 if i==2 else 1,'name':path.stem})
    for kind,(attrs,faces) in surfaces.items():
        channel={k:accessor(v,k) for k,v in attrs.items()}
        alpha=kind=='Glass'
        pbr=dict(baseColorFactor=[1.,1.,1., .071 if alpha else 1.],roughnessFactor=1.,metallicFactor=1.)
        mat=dict(name='M_SC_'+meta['key']+'_'+kind,pbrMetallicRoughness=pbr)
        if alpha:
            mat['alphaMode']='BLEND'
            mat['doubleSided']=False
        if kind=='W2':
            mat['doubleSided']=True
            pbr.update(baseColorFactor=[.083,.524,.72,1.],roughnessFactor=.254,metallicFactor=.071)
            mat['extras']={'COLOR_0':['displacement','thin_rim','foam','reserve'],'UV':'continuous'}
        elif kind=='Foliage':
            pbr.update(baseColorTexture={'index':3,'texCoord':0},roughnessFactor=.698,metallicFactor=0.)
            mat.update(doubleSided=True,alphaMode='MASK',alphaCutoff=.48)
        else:
            pbr['baseColorTexture']={'index':0,'texCoord':1}
            pbr['metallicRoughnessTexture']={'index':1,'texCoord':1}
            mat['occlusionTexture']={'index':1,'texCoord':1}
            mat['normalTexture']={'index':2,'texCoord':0}
        idx=len(head['materials'])
        head['materials'].append(mat)
        head['meshes'][0]['primitives'].append(dict(attributes=channel,indices=accessor(faces,'indices'),material=idx,mode=4))
    head['buffers']=[dict(byteLength=len(payload))]
    doc=json.dumps(head,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('utf8')
    doc+=b' '*(-len(doc)%4)
    payload.extend(b'\0'*(-len(payload)%4))
    length=28+len(doc)+len(payload)
    with tgt.open('xb') as f:
        f.write(struct.pack('<4sIIII',b'glTF',2,length,len(doc),0x4e4f534a))
        f.write(doc)
        f.write(struct.pack('<II',len(payload),0x004e4942))
        f.write(payload)
    if tgt.stat().st_size!=length:raise RuntimeError('头长度不一致')
    meta['materials']=[m['name'] for m in head['materials']]
    meta['textures']=[dict(file=p.name,sha256=sha(p)) for p,d in textures]
    meta['bytes']=length
    meta['sha256']=sha(tgt)
    meta['file']=tgt.name
def path_for(batch,lod):
    folder=batch/'Meshes'
    if lod:folder=folder/('LOD'+str(lod))
    folder.mkdir(parents=True,exist_ok=True)
    return folder
def work(directory,batch,mask):
    tex=batch/'Textures'
    tex.mkdir(parents=True,exist_ok=True)
    index=[]
    for path in sorted(directory.glob('*.npz')):
        if mask and not any(a in path.stem for a in mask):continue
        meta,final,textures=prepare(path,tex)
        lod=meta['lod']
        dest=path_for(batch,lod)/(meta['mesh']+('_L'+str(lod) if lod else '')+'.glb')
        write_glb(dest,meta,final,textures)
        meta['uri']=dest.relative_to(batch).as_posix()
        rec(dest.with_suffix('.json'),meta)
        index.append({'file':meta['uri'],'tris':meta['triangles'],'bytes':meta['bytes'],'issues':len(meta['defects'])})
        print(dest.name,meta['triangles'],'三角面，边异常记录',len(meta['defects']),flush=True)
    if not index:raise RuntimeError('没有派生件')
    return index
if __name__=='__main__':
    folder,target,*keys=sys.argv[1:]
    batch=BIN if target=='Final' else EV/target
    work(SRC/folder,batch,keys)