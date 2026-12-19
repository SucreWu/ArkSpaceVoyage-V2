"""直接打开已签收的 Arc07 母版。核对结构与桥体，只在独立另存稿中换入窗材、构件表面和绿植。"""
import sys
from pathlib import Path
from types import SimpleNamespace
from collections import defaultdict
sys.dont_write_bytecode=True
studio=Path(__file__).resolve().parent
root,label=sys.argv[sys.argv.index('--')+1:][:2]
sys.path[:0]=[str(studio),str(Path(root)/'Tools')]
from exchange12 import *
from terrace_kit import Cell
from mathutils import Matrix
import street12,house12,garden12,trim12
from span12 import Run
from collections import Counter
from buffer import sha
meta07=read(SRC/'bend_Arc07.json')

def structure():
    # 以放行脚本单独求出原桥面、支承、栏杆、墙体与挑板。窗口、花槽和树冠不属于冻结轮廓。
    prev=Cell.__init__,Run.infill,Run.hedge,street12.planter
    def memo(self,key,*a,**kw):
        self.key=key
        self.matrix=Matrix.Identity(4)
        self.areas={}
        self.objs={}
        self.name=key
    def skip(*args,**kwargs):pass
    try:
        Cell.__init__=memo
        Run.infill=Run.hedge=street12.planter=skip
        items=create_city()
    finally:
        Cell.__init__,Run.infill,Run.hedge,street12.planter=prev
    return {c.key+'_'+k:(np.array(v),fs) for c in items for k,(v,fs,pal) in c.objs.items()}

def compare(need,members):
    # 核对整面顶点顺序和世界坐标，兼容 Blender 以物体原点存储局部坐标的浮点舍入。
    inspected={}
    for key,(points,panels) in need.items():
        obj=members[key]
        pos=floats(obj.data.vertices,'co',3)+np.array(obj.location)
        lookup=defaultdict(list)
        for p in obj.data.polygons:
            a=pos[list(p.vertices)]
            lookup[(len(a),*np.floor(a.mean(0)*.8+.05).astype(int))].append(a)
        err=0.
        for f in panels:
            sheet=points[list(f)]
            runs=lookup[(len(sheet),*np.floor(sheet.mean(0)*.8+.05).astype(int))]
            delta=min((np.abs(sheet-x).max() for x in runs),default=1.)
            if delta>.00004:
                delta=min(np.abs(sheet-pos[list(p.vertices)]).max() for p in obj.data.polygons if len(p.vertices)==len(f))
            err=max(err,float(delta))
        assert err<.00004,(key,err)
        inspected[key]=dict(polygons=len(panels),maxErrorM=err)
    return inspected

def stamp_near(scene):
    objects=[o for cl in scene.collection.children if cl.name in ['TW_LeftAccess','TE_RightFinish','TR_Final'] for o in cl.all_objects]
    assert len(objects)==meta07['baseObjects']==140
    result=stamp(objects)
    assert result==meta07['frozenSHA']
    return result

def save_uv(cell):
    # 两组 UV 存实际分户坐标和窗洞世界高度。把相位与色温强度存进 Blender 角点色，回读时直接导出。
    for k,rows in getattr(cell,'windows',{}).items():
        obj=cell.col.objects[cell.key+'_'+k]
        mesh=obj.data
        assert len(rows)==len(mesh.polygons)
        uv0=mesh.uv_layers.new(name='Room')
        uv1=mesh.uv_layers.new(name='Height')
        rgba=mesh.color_attributes.new(name='Daylight',type='FLOAT_COLOR',domain='CORNER')
        uv0,uv1=mesh.uv_layers['Room'],mesh.uv_layers['Height']
        for poly,(a,b,z,h,seed,red) in zip(mesh.polygons,rows):
            for i,u,v in zip(poly.loop_indices,[a,b,b,a],[0.,0.,1.,1.]):
                uv0.data[i].uv=(u,v)
                uv1.data[i].uv=(z,h)
                rgba.data[i].color=(red,.433,.234,seed)
        obj['ueMaterial']='M_CT_Apartments'
        mesh.update()

def collect(cells):
    packs=defaultdict(list)
    notes=[]
    used=set()
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    for c in cells:
        for obj in c.col.objects:
            mesh,p,n,ids,t=corners(obj,dg)
            assert len(t)
            xyz=p[ids]
            s=obj.get('ueMaterial','M_BL_Finish')
            if s=='M_CT_Apartments':
                uv=floats(mesh.uv_layers['Room'].data,'uv',2)
                mr=floats(mesh.uv_layers['Height'].data,'uv',2)
                rgba=floats(mesh.color_attributes['Daylight'].data,'color',4)
                assert np.all(mr[:,1]>1.9) and rgba[:,3].min()>.0,(obj.name,mr[0:3],rgba[0:3])
            else:
                mat=floats(mesh.polygons,'material_index',1,np.int32).ravel()
                ix=np.repeat(mat,floats(mesh.polygons,'loop_total',1,np.int32).ravel())
                uv=np.full((len(ix),2),5.)
                mr=np.array([(m.metallic,m.roughness) for m in mesh.materials])[ix]
                rgba=np.array([(*m.diffuse_color[:3],float(m['bounce'])) for m in mesh.materials])[ix]
            used.update(m.name for m in mesh.materials)
            normal=to_ue(n)
            v=section(to_ue(xyz)*100.,normal,tangents(normal),[uv,mr],rgba)
            a=v[t,:3]
            check=(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])*v[t[:,0],3:6]).sum(1)
            assert np.max(check)<-.00001,(obj.name,np.max(check),xyz[t[np.argmax(check)]])
            t,reduction=trim12.optimise(label,obj.name,s,v,t)
            if len(t):packs[s].append((v,t))
            lo=p.min(0);hi=p.max(0)
            assert lo[1]>36. and hi[1]<144. and lo[2]>-.03 and hi[2]<36.54,(obj.name,lo,hi)
            notes.append(dict(group=c.key,object=obj.name,triangles=len(t),material=s,low=lo.round(5).tolist(),high=hi.round(5).tolist(),**reduction))
    assert not any(n.startswith('SC_V12') for n in used)
    slots=[]
    for s,pairs in sorted(packs.items()):
        mat,tri=join(pairs)
        if label=='Dawn03' and s=='M_BL_Finish':
            # 精简索引未引用的角点，不改余下面的属性、顺序或绕向。
            keys,indices=np.unique(tri,return_inverse=True)
            mat,tri=mat[keys],indices.reshape((-1,3))
        buf,ix=np.unique(mat,axis=0,return_inverse=True)
        slots.append((s,np.ascontiguousarray(buf,dtype='<f4'),ix.ravel()[tri]))
    assert [s for s,_,_ in slots]==['M_BL_Finish','M_CT_Apartments']
    return slots,notes,sorted(used)

def build():
    original=Path(bpy.data.filepath)
    assert bpy.app.background and original.parent.name=='v012' and original.name=='SC_D07_Bend_Arc07.blend' and sha(original)==meta07['masterSHA']
    assert label.isalnum() and label.isascii() and SRC.parents[1].name=='v012'
    path=studio.parent/('SC_D07_Street_'+label+'.blend')
    assert not path.exists()
    scene=bpy.context.scene
    before=stamp_near(scene)
    need=structure()
    approved=compare(need,scene.objects)
    # 源文件只读。解除后台副本中原体块集合对当前场景的引用，不修改 Arc07 文件。
    for c in list(scene.collection.children):
        if c.name.startswith('Bend_'):
            for obj in list(c.objects):
                obj.name='Ref_'+obj.name
                obj.data.name='Ref_'+obj.data.name
            c.name='Ref_'+c.name
            scene.collection.children.unlink(c)
    scene.name='SC_D07_Street_'+label
    scene['approvedSHA']=meta07['masterSHA']
    base=table(SRC/'Frozen/Survey/layout.json')
    house12.attach()
    garden12.attach()
    cells=create_city()
    for c in cells:
        house12.convert(c)
        save_uv(c)
    bpy.context.view_layer.update()
    completed=compare(need,scene.objects)
    assert before==stamp_near(scene)
    slots,notes,materials=collect(cells)
    assert len(garden12.trees)==12
    assert len(house12.glass)>260
    print('套材导出统计',[(s,len(t)) for s,v,t in slots],'户数',len(house12.glass),'枝叶槽',len(garden12.pots),'小树',len(garden12.trees))
    print('结构直接核对',len(need),sum(o['polygons'] for o in completed.values()),'步桥原件',approved['Bend_Interchange_Arcade'],'套材后',completed['Bend_Interchange_Arcade'])
    meshes={}
    for key,b in meta07['meshes'].items():
        actual=b['mesh']
        assert sha(GEO/(actual+'.d7m'))==b['sha256']
        streams=[(s,v,t) for s,v,t in pieces(actual) if s!='M_BL_Finish']
        if key=='Turn':streams+=slots
        name='SM_B12_'+label+'_'+key
        assert not (GEO/(name+'.d7m')).exists()
        meshes[key]=emit(name,streams,b['pivot'])
        meshes[key]['original']=base[key]['mesh']
    record=dict(version='v012',stage='远街套材',passID=label,baseSHA=meta07['baseSHA'],approvedSHA=meta07['masterSHA'],
        baseObjects=140,frozenSHA=before,meshes=meshes,cut=meta07['cut'],parts=notes,materials=materials,
        structural=dict(approved=approved,finished=completed),windows=house12.glass,planters=garden12.pots,trees=garden12.trees)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
    record['masterSHA']=sha(path)
    write(SRC/('bend_'+label+'.json'),record)
    print('已另存套材母版',path)
if __name__=='__main__':build()
