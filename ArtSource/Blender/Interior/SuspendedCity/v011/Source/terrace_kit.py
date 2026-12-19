"""悬海城近街模组。局部正 X 指向街心，正 Y 沿立面向右，Z 向上，长度为米。"""
from pathlib import Path
from math import pi,sin,cos,sqrt,radians
import sys,os
import bpy,numpy as np
from mathutils import Vector,Matrix
from contextlib import contextmanager
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from buffer import *
from derive import corners,uv_plane,tangents,to_ue,floats

# 线性底色、近场反射、粗糙度、金属度。对室内灯、织物和叶片分别设定反射。
palette={
'Ceramic':(.63,.595,.486,.135,.589,.083),
'Chalk':(.746,.695,.563,.16,.62,.09),
'Bone':(.47,.45,.385,.106,.65,.095),
'Sand':(.48,.386,.25,.15,.61,.10),
'Warm':(.62,.39,.155,.358,.58,.07),
'Basalt':(.096,.135,.158,.081,.61,.12),
'Graphite':(.042,.077,.085,.12,.43,.47),
'Ink':(.015,.024,.033,.052,.49,.11),
'Rubber':(.013,.022,.019,.037,.88,.0),
'Petrol':(.036,.171,.181,.132,.48,.31),
'Sage':(.126,.298,.271,.15,.49,.27),
'Bronze':(.51,.227,.079,.202,.38,.51),
'Copper':(.616,.331,.155,.217,.405,.47),
'Handrail':(.448,.208,.076,.236,.431,.24),
'Titanium':(.278,.323,.318,.12,.382,.52),
'Light':(.997,.721,.372,.979,.47,.014),
'Milk':(.927,.663,.391,.69,.59,.014),
'Glass':(.059,.139,.17,.273,.27,.34),
'Dusk':(.035,.056,.077,.36,.75,.04),
'Wood':(.36,.145,.061,.304,.54,.08),
'Oak':(.574,.278,.096,.372,.614,.019),
'Moss':(.285,.362,.162,.33,.78,.009),
'Clay':(.49,.158,.071,.31,.723,.05),
'Leaf':(.132,.294,.047,.269,.672,.01),
'Tender':(.364,.525,.082,.338,.635,.01),
'Laurel':(.055,.169,.046,.232,.68,.01),
'Fern':(.083,.226,.136,.292,.701,.01),
'Soil':(.048,.039,.028,.048,.892,0.),
'Glow':(.99,.476,.194,.883,.49,.0),
'Sheer':(.795,.605,.378,.384,.76,.0),
'Shade':(.405,.283,.18,.334,.775,.0),
'Pages':(.776,.693,.502,.37,.74,.0),
'Fabric':(.165,.297,.248,.309,.84,.0),
'Wick':(.905,.568,.251,.543,.509,.03),
'Teal':(.102,.597,.502,.57,.412,.18),
'Apt':(.733,.433,.234,.68,.54,.0),
}
def use(name):
    name='SC_'+name
    mat=bpy.data.materials.get(name)
    if mat:return mat
    mat=bpy.data.materials.new(name)
    col=palette[name[3:]]
    mat.diffuse_color=(*col[:3],1.)
    mat.roughness=col[4];mat.metallic=col[5]
    mat['bounce']=col[3]
    return mat

class Cell:
    def __init__(self,key,origin=(0.,0.,0.),yaw=0.):
        self.key=key
        self.origin=tuple(origin)
        self.matrix=Matrix.Translation(Vector(origin))@Matrix.Rotation(radians(yaw),4,'Z')
        self.col=bpy.data.collections.new(key)
        bpy.context.scene.collection.children.link(self.col)
        self.col['origin']=list(origin)
        self.areas={}
        self.objs={}
        self.name=key
    def part(self,key,lamp=None,spread=1.,behind=False):
        self.name=key
        if lamp:
            mat=self.matrix.inverted()
            self.areas[key]=[[*mat[1]],[*mat[2]],float(lamp[0]),float(lamp[1]),float(spread),int(behind)]
    @contextmanager
    def shift(self,x=0,y=0,z=0,yaw=0):
        old=self.matrix
        self.matrix=old@Matrix.Translation((x,y,z))@Matrix.Rotation(radians(yaw),4,'Z')
        try:yield self
        finally:self.matrix=old
    def mesh(self,pts,faces,colors):
        pts=[self.matrix@Vector(p) for p in pts]
        vs,polys,mats=self.objs.setdefault(self.name,([],[],[]))
        n=len(vs);vs.extend(pts)
        polys.extend([tuple(i+n for i in f) for f in faces])
        if isinstance(colors,str):mats.extend([colors]*len(faces))
        else:
            assert len(colors)==len(faces)
            mats.extend(colors)
    def prism(self,pts,start,end,col,axis=0,caps='both'):
        # 沿指定轴拉伸。截面使用循环右手顺序，两个封口允许单独选择。
        assert end>start,(self.name,start,end)
        n=len(pts);vs=[]
        for constant in (start,end):
            for u,v in pts:
                vals=[constant,u,v]
                vs.append(vals[-axis:]+vals[:-axis] if axis else vals)
        faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        if caps in ('both','back'):faces.append(tuple(reversed(range(n))))
        if caps in ('both','front'):faces.append(tuple(range(n,2*n)))
        self.mesh(vs,faces,col)
    def box(self,col,x1,x2,y1,y2,z1,z2,bev=0.,axis=0,caps='both'):
        low=[x1,y1,z1];high=[x2,y2,z2]
        a,b=[low[i%3] for i in (axis+1,axis+2)]
        c,d=[high[i%3] for i in (axis+1,axis+2)]
        assert c>a and d>b,(self.key,self.name,low,high)
        r=min(bev,(c-a)*.44,(d-b)*.44)
        if r>.001:
            ring=[(a+r,b),(c-r,b),(c,b+r),(c,d-r),(c-r,d),(a+r,d),(a,d-r),(a,b+r)]
        else:ring=[(a,b),(c,b),(c,d),(a,d)]
        self.prism(ring,low[axis],high[axis],col,axis,caps)
    def rod(self,col,a,b,r=.04,sides=6,upper=None,cap=True):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        side=d.cross(Vector((0.,0.,1.) if abs(d.z)<.91 else (0.,1.,0.))).normalized()
        up=d.cross(side).normalized()
        if upper is None:upper=r
        pts=[]
        for p,k in [(a,r),(b,upper)]:
            for i in range(sides):
                f=2*pi*i/sides+pi/sides
                pts.append(p+side*(k*cos(f))+up*(k*sin(f)))
        faces=[(i,(i+1)%sides,sides+(i+1)%sides,sides+i) for i in range(sides)]
        if cap:faces.extend([tuple(reversed(range(sides))),tuple(range(sides,2*sides))])
        self.mesh(pts,faces,col)
    def strut(self,col,a,b,width=.12,thick=.09,reference=(0,1,0)):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        j=d.cross(Vector(reference)).normalized()
        u=j.cross(d).normalized()
        assert u.length>.98
        pts=[p+u*(s*width/2)+j*(t*thick/2) for p in (a,b) for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.mesh(pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],col)
    def panel(self,col,verts,double=False):
        n=len(verts)
        f=[tuple(range(n))]
        if double:f.append(tuple(reversed(range(n))))
        self.mesh(verts,f,col)
    def build(self):
        for key,(pts,faces,pal) in self.objs.items():
            mesh=bpy.data.meshes.new(self.key+'_'+key)
            pivot=sum(pts,Vector())/len(pts)
            mesh.from_pydata([v-pivot for v in pts],[],faces)
            assert not mesh.validate(),key
            obj=bpy.data.objects.new(mesh.name,mesh)
            obj.location=pivot
            if key in self.areas:obj['fill']=json.dumps(self.areas[key])
            if key in getattr(self,'seeds',{}):obj['seed']=self.seeds[key]
            self.col.objects.link(obj)
            vals=list(dict.fromkeys(pal))
            for k in vals:obj.data.materials.append(use(k))
            ids=np.array([vals.index(c) for c in pal],dtype=np.int32)
            mesh.polygons.foreach_set('material_index',ids)
            mesh.update()
        return self.col

def emit_cell(col,prefix):
    dg=bpy.context.evaluated_depsgraph_get()
    pivot=np.array(col['origin'],dtype='f8')
    meshes=defaultdict(list)
    bounds=[];source=[]
    for obj in col.objects:
        if obj.type!='MESH':continue
        m,p,n,i,t=corners(obj,dg)
        xyz=p[i]
        texcoord=uv_plane(xyz,n)
        mat=floats(m.loop_triangles,'material_index',1,np.int32).ravel()
        names=[]
        for j in np.unique(mat):
            slot=m.materials[int(j)]
            k=slot.name[3:];names.append(k)
            selection=t[mat==j]
            use_ids,inv=np.unique(selection.ravel(),return_inverse=True)
            pt=xyz[use_ids]
            pos=to_ue(pt-pivot)*100.
            nn=to_ue(n[use_ids])
            a=texcoord[use_ids]
            u=np.tile([slot.metallic,slot.roughness],(len(a),1))
            paint=np.tile([*slot.diffuse_color[:3],float(slot['bounce'])],(len(a),1))
            label='M_BL_Finish'
            if k=='Apt':
                label='M_CT_Apartments'
                u[:]=[(pt[:,2].max()+pt[:,2].min())*.5,np.ptp(pt[:,2])]
                paint[:,3]=float(obj.get('seed',.81))
            elif obj.get('fill'):
                y,z,cy,cz,spread,behind=json.loads(obj['fill'])
                a=np.column_stack((pt@np.array(y[:3])+y[3]-cy,pt@np.array(z[:3])+z[3]-cz))/spread
                if behind:u[:,0]=-1.-u[:,0]
            else:
                a[:]=[5.,5.]
            arr=section(pos,nn,tangents(nn),[a,u],paint)
            meshes[label].append((arr,inv.reshape(-1,3)))
        bounds.append(p)
        source.append(dict(name=obj.name,parts=names,triangles=len(t),low=p.min(0).round(5).tolist(),high=p.max(0).round(5).tolist()))
    groups=[]
    from blockmesh import join
    for key,pairs in sorted(meshes.items()):
        vv,ii=join(pairs)
        vv,keep=np.unique(vv,axis=0,return_inverse=True)
        faces=keep.reshape(-1)[ii]
        p=vv[faces,:3]
        areas=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        signed=(areas*vv[faces[:,0],3:6]).sum(axis=1)
        assert signed.max()<-.0001,(col.name,key,signed.max(),len(signed[signed>=-.0001]))
        groups.append((key,np.ascontiguousarray(vv,dtype='<f4'),faces))
    world=np.concatenate(bounds)
    low=world.min(0).round(5).tolist();high=world.max(0).round(5).tolist()
    assert low[1]>=0. and high[1]<=36.,[col.name,low,high]
    item=emit('SM_'+prefix+'_'+col.name,groups,street(pivot))
    item.update(low=low,high=high,partsList=source)
    return item

def fresh(label):
    if not bpy.app.background or bpy.data.filepath:raise RuntimeError('仅允许在独立后台空场景创建新模组')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name='SC_D07_'+label
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1.
    scene['version']='v011'
    scene['domain']='Y_00_36'
    scene['axes']='X_Right_Y_Forward_Z_Up'
    scene['source']='v010'
    return scene

def package(label,prefix,cells,folder):
    dest=Path(folder)/('SC_D07_'+label+'.blend')
    if dest.exists():raise RuntimeError('保留既有母版，请另选派生文件名')
    scene=bpy.context.scene
    scene['exportKey']=prefix
    scene['modules']=[c.key for c in cells]
    for cell in cells:cell.build()
    bpy.context.view_layer.update()
    world=np.vstack([np.array([o.matrix_world@Vector(c) for c in o.bound_box]) for g in cells for o in g.col.objects])
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active
            a.region_3d.view_location=Vector((world.min(0)+world.max(0))*.5)
            a.region_3d.view_distance=float(max(10.,np.ptp(world,axis=0).max()*1.15))
            a.region_3d.view_rotation=Vector((-1.,.44,-.22) if world[:,0].mean()<0 else (1.,-.44,-.22)).to_track_quat('-Z','Y')
            a.shading.color_type='MATERIAL'
            a.overlay.show_floor=False
            a.overlay.show_axis_x=False
            a.overlay.show_axis_y=False
    items={g.key:emit_cell(g.col,prefix) for g in cells}
    bpy.ops.wm.save_as_mainfile(filepath=str(dest.resolve()),compress=True)
    write(SRC/('add_'+label+'.json'),items)
    for g,m in items.items():
        print(g,len(m['partsList']),'组，共',sum(i['triangles'] for i in m['parts']),'面',m['low'],m['high'],flush=True)
