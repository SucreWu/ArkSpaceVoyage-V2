"""固定三角面后建立平铺 UV、独立烘焙 UV、切线和通道图。所有部件保留装配来源。"""
from elements import *
def png(arr):
    h,w,c=arr.shape
    def block(t,s):
        return struct.pack('>I',len(s))+t+s+struct.pack('>I',zlib.crc32(t+s)&0xffffffff)
    # 按行选择固定的原值滤波。保持通道字节和边界可审计。
    raw=np.zeros((h,w*c+1),np.uint8)
    raw[:,1:]=arr.reshape(h,-1)
    return b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2 if c==3 else 6,0,0,0))+block(b'IDAT',zlib.compress(raw.tobytes(),7))+block(b'IEND',b'')
def texture(p,data):
    if p.exists():
        if p.read_bytes()!=data:raise FileExistsError(p)
    else:p.write_bytes(data)
    return (p,data)
def tex_norm(directory,ref=False):
    size=512 if ref else 2048
    path=directory/('T_SC_Dome_N.png' if ref else 'T_SC_Grain_N.png')
    if path.exists():return path,path.read_bytes()
    x=(np.arange(size,dtype=np.float32)+.5)/size-.5
    u,v=x[None,:],-x[:,None]
    if ref:
        r=np.maximum(0,1-(u*u+v*v)*6.64)
        # 中心隆起。向上为 +V，绿通道大于一半。
        a=u*r*2.8;b=v*r*2.8
    else:
        a=.016*np.sin(u*128*tau)+.006*np.cos(v*96*tau)
        b=.016*np.sin(v*128*tau)+.006*np.cos(u*96*tau)
    s=np.sqrt(1+a*a+b*b)
    img=np.stack((a/s,b/s,1/s),axis=-1)
    return texture(path,png(np.rint((img+1)*127.5).astype(np.uint8)))
def charts(f,key):
    # 投影平面一致且共边的三角面形成同一个岛。不同物体、背向面和硬转角分岛。
    n=len(f)
    parent=list(range(n))
    edge={}
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for i,(a,b,c) in enumerate(f.tolist()):
        for u,v in ((a,b),(b,c),(c,a)):
            pair=(min(u,v),max(u,v))
            j=edge.get(pair,-1)
            if j==-1:edge[pair]=i
            elif key[i]==key[j]:parent[root(i)]=root(j)
    islands=defaultdict(list)
    for i in range(n):islands[root(i)].append(i)
    return list(islands.values())
def volume(v,f):
    p=v.astype(np.float64)-np.mean(v,axis=0)
    tri=p[f]
    return np.einsum('ij,ij->i',tri[:,0],np.cross(tri[:,1],tri[:,2])).sum()/6
def inspect(v,f):
    oriented=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],axis=0)
    keys=oriented.min(axis=1).astype(np.int64)*len(v)+oriented.max(axis=1)
    unique,idx,count=np.unique(keys,return_inverse=True,return_counts=True)
    winding=np.bincount(idx.flatten(),weights=np.sign(oriented[:,0]-oriented[:,1]))
    return int(np.count_nonzero(count==1)),int(np.count_nonzero(count>2)),int(np.count_nonzero((count==2)&(winding!=0)))
def unfold(info,data):
    v=data['v'].astype(np.float64)
    f=data['f'].copy()
    custom=info['slot'] in ['W2','Foliage']
    a,b,c=inspect(v,f)
    if not custom and a+b+c==0 and volume(v,f)<0:f=f[:,[0,2,1]]
    p=v[f]
    area=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    size=np.linalg.norm(area,axis=1)
    if size.min()<1e-11:raise ValueError('退化面 '+info['name']+' '+str(size.min()))
    n=area/size[:,None]
    count=len(f)
    axes=np.argmax(abs(n),axis=1)
    ids=np.arange(count)
    sign=np.sign(n[ids,axes])
    key=axes*2+(sign>0)
    # 急弯的木质枝干在环间断开，折叶在上下表面断开。避免跨三角片投影折回。
    if info['name'].startswith('Bole_'):key+=6*(ids//2)
    if info['name'].startswith('Home_Herbs'):key+=6*(ids//4)
    iu=(axes+1)%3
    iv=(axes+2)%3
    # 对最大分量投影，镜像面翻转 V。用每角实际差分计算切线。
    flat=np.stack([p[ids,:,iu],p[ids,:,iv]*sign[:,None]],axis=2)
    uv=flat/8
    if 'uv' in data:uv=data['uv'][f]
    if info['name']=='NormalPlate':
        uv=np.full_like(uv,.001)
        # 法线凸点只覆盖向街的整块正面。
        front=n[:,1]<-.99
        uv[front, :,0]=(p[front,:,0]-2.337)/.731
        uv[front, :,1]=(p[front,:,2]-.517)/.731
        uv[~front]=flat[~front]*.0007+.01
    normal=np.repeat(n[:,None,:],3,axis=1)
    if 'normal' in data:normal=norm(data['normal'][f].astype(np.float64))
    elif info['shade']=='soft':
        adj=np.zeros(v.shape)
        for j in range(3):np.add.at(adj,f[:,j],n)
        avg=norm(adj)[f]
        good=(avg*normal).sum(axis=-1)>.76
        normal[good]=avg[good]
    u0=uv[:,1]-uv[:,0];u1=uv[:,2]-uv[:,0]
    det=u0[:,0]*u1[:,1]-u0[:,1]*u1[:,0]
    if np.abs(det).min()<1e-17:raise ValueError('UV 零面积 '+info['name'])
    t=((p[:,1]-p[:,0])*u1[:,1,None]-(p[:,2]-p[:,0])*u0[:,1,None])/det[:,None]
    tang=np.repeat(t[:,None,:],3,axis=1)
    if 'tangent' in data:tang=data['tangent'][f]
    tang=norm(tang-(tang*normal).sum(axis=-1,keepdims=True)*normal)
    tang=np.concatenate((tang,np.repeat(np.sign(det)[:,None,None],3,axis=1)),axis=-1)
    color=np.ones((count,3,4),np.float32)
    if 'rgba' in data:color=data['rgba'][f]
    if np.min(color)<0 or np.max(color)>1:raise ValueError('颜色越界 '+info['name'])
    if info['name'].startswith('Channel_'):
        color[:,:,:3]=np.eye(3)[int(info['name'][-1])]
    uvb=data['uvb'][f] if 'uvb' in data else np.zeros_like(uv)
    buf={'POSITION':p,'NORMAL':normal,'TANGENT':tang,'TEXCOORD_0':uv,'TEXCOORD_1':uvb,'COLOR_0':color}
    ret=[]
    if info['slot']!='W2':
        pieces=charts(f,key) if info['slot']!='Foliage' else [list(range(i,i+4)) for i in range(0,count,4)]
        for group in pieces:
            gi=np.asarray(group,dtype=np.int32)
            local2=flat[gi] if info['slot']!='Foliage' else uv[gi]*.34
            lower=local2.min(axis=(0,1))
            upper=local2.max(axis=(0,1))
            extent=upper-lower
            if np.any(extent<1e-9):raise ValueError('空白 UV 岛 '+info['name'])
            ret.append((extent,local2-lower,gi,buf,info,float(np.mean(n[gi,2]))))
    return buf,ret,[a,b,c],float(np.sum(size)*.5)
def arrange(charts,size):
    # 从大到小按高度分行。将长边设为水平方向，内缩两侧各保留一半缩小采样间距。
    margin=max(2,int(round(8*size/2048)))
    extent=np.asarray([q[0] for q in charts])
    rot=extent[:,1]>extent[:,0]
    span=extent.copy()
    span[rot]=extent[rot,::-1]
    def test(scale):
        wh=np.maximum(2,np.ceil(span*scale).astype(np.int32))+2*margin+1
        order=np.lexsort((-wh[:,0],-wh[:,1]))
        cursor=margin
        y=margin
        h=0
        result=np.zeros((len(charts),4),np.int32)
        for ix in order:
            w,z=map(int,wh[ix])
            if cursor+w>size-margin:cursor=margin;y+=h;h=0
            if y+z>size-margin or w>size-2*margin:return None
            result[ix]=[cursor,y,w,z]
            h=max(h,z)
            cursor+=w
        return result
    lo=0;hi=4096
    best=test(0)
    if best is None:raise RuntimeError('图集在安全间距下无法排入 '+str(len(charts))+' 个岛')
    for _ in range(16):
        scale=(lo+hi)*.5
        layout=test(scale)
        if layout is None:hi=scale
        else:best=layout;lo=scale
    if lo<=0:raise ValueError('无法排布图集')
    for j,(extent,q,ix,data,info,nz) in enumerate(charts):
        x,y,w,h=best[j]
        a=q/extent
        if rot[j]:a=np.stack([a[...,1],1-a[...,0]],axis=2)
        a=a*np.array([w-2*margin-1,h-2*margin-1])+np.array([x+margin+.5,y+margin+.5])
        # 存入时仍用 UV 向上。PNG 行号从上到下留给结束时统一翻 V。
        data['TEXCOORD_1'][ix]=a/size
    return best,dict(独立岛数=len(charts),图集宽度=size,最小预留像素=2*margin,基准密度像素每米=round(lo,3),矩形占比=round(float((best[:,2]*best[:,3]).sum())/size**2,4))
def bake(charts,layout,size,base,stem):
    # 使用实测材色与按岛投射的 AO。每个色块延伸到该岛的采样留边，防止缩小时混入相邻工件。
    atlas=np.full((size,size,3),127,np.uint8)
    orm=np.full_like(atlas,[255,140,0])
    for rect,island in zip(layout,charts):
        x,y,w,h=rect
        extent,uv,ix,buf,info,nz=island
        hue,rough,metal=MAT[info['mat']]
        if info['name'].startswith('Channel_'):hue=[1,1,1]
        if info['mat']=='lit':hue=[1.0,.82,.57]
        ao=info.get('occlusion',1.0)
        atlas[size-y-h:size-y,x:x+w,:]=srgb(hue)
        orm[size-y-h:size-y,x:x+w,:]=np.rint(np.clip([ao,rough,metal],0,1)*255)
    return [texture(base/(stem+'_C.png'),png(atlas)),texture(base/(stem+'_ORM.png'),png(orm))]
def prepare(path,texdir):
    meta,parts=load_bundle(path)
    surfaces=defaultdict(list)
    sheet=[];issues=[];area=0
    names=[]
    for info,data in parts:
        buf,charts0,defects,geomarea=unfold(info,data)
        if sum(defects):issues.append([info['name'],*defects])
        sheet.extend(charts0)
        surfaces[info['slot']].append(buf)
        names.append([info['name'],info['mat'],len(data['f'])])
        area+=geomarea
    key=meta['key']
    stem='T_SC_'+key+'_L'+str(meta['lod'])
    textures=[]
    if sheet:
        size=2048 if len(sheet)>315 or key in ('Home_Bay','Kiosk_Frame','Arbor','Pool','Guard') else (1024 if len(sheet)>100 else 512)
        while True:
            try:rects,packing=arrange(sheet,size);break
            except RuntimeError:
                if size>=2048:raise
                size*=2
        textures=bake(sheet,rects,size,texdir,stem)
        textures.append(tex_norm(texdir,key=='Measure'))
        if 'Foliage' in surfaces:
            leaf=texdir/'T_SC_Leaf_RGBA.png'
            textures.append(texture(leaf,leaf.read_bytes()))
    else:packing={'类型':'悬海统一参数域，两块共用 UV1 边界。'}
    final={}
    for slot,segments in surfaces.items():
        fields={k:np.concatenate([s[k] for s in segments],axis=0).reshape(-1,segments[0][k].shape[-1]).astype('<f4') for k in segments[0]}
        # 角点共享仅限所有属性完全相同的记录。避免合并窗口反面、法向硬边或遮罩边界。
        raw=np.hstack(list(fields.values()))
        if not np.isfinite(raw).all():raise ValueError(key+' 出现非有限值')
        _,idx,inv=np.unique(raw,return_index=True,return_inverse=True,axis=0)
        fields={k:v[idx] for k,v in fields.items()}
        final[slot]=(fields,inv.reshape(-1,3).astype(np.int32))
    meta['parts']=names
    meta['charts']=packing
    meta['defects']=issues
    meta['surface']=round(area,5)
    meta['vertices']=sum(len(x['POSITION'])for x,f in final.values())
    meta['triangles']=sum(len(f)for x,f in final.values())
    meta['bounds']=limits(np.concatenate([x['POSITION']for x,f in final.values()]))
    return meta,final,textures
