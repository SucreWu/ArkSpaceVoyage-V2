"""用真实 GLB 的角点、原型分件和记录的枢轴复算移动。独立于母版中先前的动画检查。"""
import sys,bpy
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decode import *
def get_slot(m):
    if m in ('glass','laminate'):return 'Glass'
    if m=='leafCard':return 'Foliage'
    if m=='Tide':return 'W2'
    return 'Body'
def assembly(folders,level=0):
    models={};pieces=defaultdict(list);geometry={};motion={};signatures={}
    for tag in folders:
        root=BIN if tag=='Final' else EV/tag
        for p in sorted((root/'Meshes'/('LOD'+str(level)if level else '')).glob('*.glb')):
            m=read(p.with_suffix('.json'))
            if m['group'] not in ['Kiosk','Home','Guard']:continue
            doc,q,im=read_glb(p)
            assert sha(p)==m['sha256']
            signatures[p.name]=m['sha256']
            bymat={}
            for name,mat,n in m['parts']:bymat.setdefault(get_slot(mat),[]).append((name,n))
            assert len(q)==len(bymat)
            for ins in m['instances']:
                key=ins['id']
                assert key not in models
                org=np.asarray(ins['translation'])
                rad=radians(ins['angleZ'])
                rot=np.array([[cos(rad),sin(rad),0],[-sin(rad),cos(rad),0],[0,0,1]])
                models[key]=org
                motion[key]=m['motion']
                for (a,i),parts in zip(q,bymat.values()):
                    v=a['POSITION'].astype(np.float64)@rot+org
                    off=0
                    for name,f in parts:
                        face=i[off:off+f];off+=f
                        who=key+'/'+name
                        if who in geometry:who=who+'_%d'%off
                        pts,b=np.unique(face.flatten(),return_inverse=True)
                        geometry[who]=(v[pts],b.reshape(-1,3))
                        pieces[key].append(who)
                    assert off==len(i)
    return models,pieces,geometry,motion,signatures
def joined(g,parts):
    v=[];idx=[];offset=0;names=[]
    for k in parts:
        a,b=g[k]
        idx.extend((b+offset).tolist())
        offset+=len(a)
        v.append(a)
        names.extend([k]*len(b))
    return np.vstack(v),idx,names
def rotation(t):
    a=radians(t)
    return np.array([[cos(a),sin(a),0],[-sin(a),cos(a),0],[0,0,1]])
def poses(points,origin,motion):
    q=points
    yield '原位',0,points
    for key,action in [('degrees','解锁'),('delta','脱开'),('extract','后抽'),('openToClosed','闭合'),('closedToOpen','开启')]:
        if key not in motion:continue
        if key=='degrees':
            ang=motion[key];steps=int(abs(ang))
            for j in range(1,steps+1):
                out=(q-origin)@rotation(ang*j/steps)+origin
                yield action,j,out
            q=out
        else:
            delta=np.asarray(motion[key])
            steps=int(round(np.linalg.norm(delta)*1000))
            for j in range(1,steps+1):yield action,j,q+delta*(j/steps)
            q=q+delta
def bvh(pts,idx):return BVHTree.FromPolygons(pts.tolist(),idx,all_triangles=True)
def check_slot(model,parts,geometry,motion,keys):
    names=list(geometry)
    fixed={}
    def at(k):
        x=geometry[k][0]
        if k in shift:x=x+shift[k]
        return x
    record={}
    for key in keys:
        shift={}
        if key in ('L1','L2','L3','R1','R2','R3'):
            door='Hatch_'+key[0]
            shift={k:np.asarray(motion[door]['closedToOpen']) for k in parts[door]}
        lo=np.array([at(k).min(0) for k in names]);hi=np.array([at(k).max(0)for k in names])
        pts,idx,what=joined(geometry,parts[key])
        mobile=set(parts[key])
        keep=np.array([k not in mobile for k in names])
        stats=Counter();hits=Counter();example=[];touch=set()
        count=0
        for act,step,x in poses(pts,model[key],motion[key]):
            stats[act]+=1
            a=x.min(0);z=x.max(0)
            candidates=np.flatnonzero(keep & (hi>=a-1.e-6).all(1) & (lo<=z+1.e-6).all(1))
            errors_here=[]
            if not len(candidates):continue
            curr=bvh(x,idx)
            for j in candidates:
                tag=names[j]
                cache=(tag,tag in shift)
                if cache not in fixed:
                    fixed[cache]=bvh(at(tag),geometry[tag][1].tolist())
                coll=curr.overlap(fixed[cache])
                if not coll:continue
                for w in {what[i]for i,_ in coll}:
                    label=tag.split('/')[1]
                    root=w.split('/')[1]
                    # 只豁免明确的支承面相接，且要求相接轴重叠不超过 0.01 毫米。
                    support=(act=='原位' and (label.startswith(('Case_Rest_','Case_Deck_')) and root.startswith('Case_Tray_') or label=='Brew_Tray' and root=='Cup_Foot')) or (key.startswith('Hatch_') and label in ['Case_UpperGuide','Case_LowerGuide'])
                    support=support or (key=='Staff_Door' and label=='Door_Runner' and root.startswith('Door_Wheel'))
                    if support:
                        q=geometry[w][0]
                        if key.startswith('Hatch_'):q=q+np.asarray(motion[key]['closedToOpen'])*step/760
                        if min(abs(hi[j,2]-q[:,2].min()),abs(lo[j,2]-q[:,2].max()))<.00001:
                            touch.add((w,tag))
                            continue
                    hits[(w,tag)]+=1;errors_here.append((w,tag))
            if errors_here:
                count+=1
                if len(example)<5:example.append([act,step,errors_here])
        record[key]={'检查位置':sum(stats.values()),'分项':dict(stats),'相交位置':count,'相交计次':[[*p,c]for p,c in hits.most_common(25)],'正常接触':sorted(touch),'示例':example,'终点世界盒米':limits(x)}
        if count:print('复查',key,count,record[key]['相交计次'][:4],flush=True)
    return record
def run():
    tag,*folders=sys.argv[sys.argv.index('--')+1:]
    model,parts,g,motion,h=assembly(folders)
    keys=['Cup_L','Cup_R','Filter_Left','Filter_Right','Hatch_L','Hatch_R','L1','L2','L3','R1','R2','R3','Staff_Door','Slide_A','Slide_B']
    out=check_slot(model,parts,g,motion,keys)
    def bounds(k):return np.array(limits(g[k][0]))
    def close(k,leaf):return bounds(k+'/'+leaf)+np.array(motion[k]['openToClosed'])
    a=close('Slide_A','Home_Door_A')
    b=close('Slide_B','Home_Door_B')
    support={k:float(bounds(k+'/Cup_Foot')[0,2]-bounds('Kiosk_Frame/Brew_Tray')[1,2]) for k in ['Cup_L','Cup_R']}
    ramp=[bounds('Home_Bay/'+k)[1,2] for k in ['Home_Threshold','Home_Threshold.001','Home_Threshold.002','Home_Guide','Home_Guide.001','Walk_Home']]
    total=sum(r['检查位置']for r in out.values())
    n=sum(r['相交位置']for r in out.values())
    h0=bounds('Home_Bay/Home_Threshold')
    h1=bounds('Kiosk_Frame/Door_Jamb')
    h2=bounds('Kiosk_Frame/Door_Jamb.001')
    metrics={'门 A 闭位':a.tolist(),'门 B 闭位':b.tolist(),'闭门搭接米':float(a[1,1]-b[0,1]),'门槛及室内落地高度米':list(map(float,ramp)),'门槛段净宽米':float(h0[1,1]-h0[0,1]),'员工门框间米':float(h2[0,0]-h1[1,0]),'员工门吊轮至导轨米':[float(bounds('Kiosk_Frame/Door_Runner')[0,2]-bounds('Staff_Door/'+k)[1,2]) for k in ['Door_Wheel','Door_Wheel.001']],'开位叶片最前米':max(float(bounds(k+'/Home_Door_'+k[-1])[1,1]) for k in ['Slide_A','Slide_B']),'密封条下缘米':float(bounds('Roller/Roll_Seal')[0,2]),'杯底与托面高度差米':support}
    rec(EV/(tag+'.json'),{'环境':'Blender '+bpy.app.version_string+' 后台，按 GLB 真实顶点和实例变换构建三角树。','来源':h,'范围':'首级移动件，每毫米或每度一次。每次移动一个刚体。取盘前仅其所在侧后门开启，放回反向复用原路。','边界':'仅测这一组交换件内的几何面相交。没有计入人体，支撑面贴合单列。不能排除完全容纳、共面及采样间穿插。转身、交付和游戏碰撞均待验。','几何':metrics,'合计位置':total,'相交位置':n,'明细':out})
    print('关节复算',total,'处，相交',n,'处',flush=True)
if __name__=='__main__':run()
