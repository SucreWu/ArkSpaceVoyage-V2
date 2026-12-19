"""材质节点、相机与版本路径。节点依照输入深度排版，便于在 Blender 里逐段调整。"""
import bpy,sys,math,json,hashlib,os
from pathlib import Path
from math import sin,cos,tau,pi,radians,exp,hypot,sqrt
from mathutils import Vector,Matrix
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
OUT=ROOT/'Saved/Cabin/SuspendedCity'/HERE.name
DER=ROOT/'ArtSource/Derived/Interior/SuspendedCity'/HERE.name
PREV=HERE.parent/'v006'/'SC_D07_Close.blend'
S=bpy.context.scene
O=bpy.data.objects
C=bpy.data.collections
M=bpy.data.materials
V=Vector
CFG=json.loads((PREV.parent/'input.json').read_text('utf8'))
sys.path.extend([str(HERE.parent/'v004')])
def lin(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def col(h,power=1):
    return tuple(lin(int(h[i:i+2],16)/255)*power for i in [0,2,4])+(1,)
def smooth(x):
    k=min(1,max(0,x))
    return k*k*(3-2*k)
def anim(data,path,values,index=-1):
    for t,v in values:
        if index<0:setattr(data,path,v)
        else:getattr(data,path)[index]=v
        data.keyframe_insert(data_path=path,index=index,frame=t)
def linear(data):
    if data.animation_data:
        for curve in data.animation_data.action.fcurves:
            for k in curve.keyframe_points:k.interpolation='LINEAR'
def group(n):
    c=C.get(n)
    if c is None:
        c=C.new(n)
        S.collection.children.link(c)
    return c
def obj(c,name,data):
    ob=O.new(name,data)
    group(c).objects.link(ob)
    return ob
def mesh(c,n,v,f,m,smooth=False):
    me=bpy.data.meshes.new(n)
    me.from_pydata(v,[],f)
    me.update()
    ob=obj(c,n,me)
    me.materials.append(m if not isinstance(m,str) else M[m])
    if smooth:
        for p in me.polygons:p.use_smooth=True
    return ob
def box(c,n,a,b,m,r=0):
    x,y,z=a
    u,v,w=b
    ob=mesh(c,n,[(x,y,z),(u,y,z),(u,v,z),(x,v,z),(x,y,w),(u,y,w),(u,v,w),(x,v,w)],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    if r:
        be=ob.modifiers.new('Round','BEVEL')
        be.width=r
        be.segments=3
        be.harden_normals=True
        ob.modifiers.new('Finish','WEIGHTED_NORMAL')
    return ob
def cam(n,loc,to,lens=45):
    d=bpy.data.cameras.new(n)
    d.lens=lens
    d.sensor_width=36
    d.sensor_fit='HORIZONTAL'
    d.clip_start=.01
    d.clip_end=650
    d.display_size=.12
    o=obj('Study','Cam_'+n,d)
    o.location=loc
    o.rotation_euler=(V(to)-V(loc)).to_track_quat('-Z','Y').to_euler()
    return o
def assign(o,m):
    if o.data.users>1:o.data=o.data.copy()
    o.data.materials[0]=m
def mat(n,base,rough=.45,metal=0,light=None):
    m=M.new('SC_'+n)
    m.diffuse_color=col(base)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=col(base)
    b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal
    if light:
        b.inputs['Emission Color'].default_value=light
        b.inputs['Emission Strength'].default_value=1
    return m
class Graph:
    def __init__(self,mat):
        self.m=mat
        self.tree=mat.node_tree
        self.ns=self.tree.nodes
        self.b=self.ns.get('Principled BSDF')
        self.out=self.ns['Material Output']
    def link(self,x,socket):
        if x is None:return
        if isinstance(x,bpy.types.NodeSocket):self.tree.links.new(x,socket)
        else:socket.default_value=x
    def n(self,typ,*args,label='',**kw):
        n=self.ns.new('ShaderNode'+typ)
        if label:n.label=label
        for key,val in kw.items():setattr(n,key,val)
        for i,j in enumerate(args):self.link(j,n.inputs[i])
        return n
    def tag(self,n,name):
        n.name=name
        return n
    def factor(self,name,val,label=''):
        n=self.tag(self.n('Value',label=label),name)
        n.outputs[0].default_value=val
        return n.outputs[0]
    def position(self):return self.n('NewGeometry').outputs['Position']
    def attr(self,name):return self.n('Attribute',attribute_name=name).outputs['Fac']
    def mth(self,op,*args,clamp=False):return self.n('Math',*args,operation=op,use_clamp=clamp).outputs[0]
    def add(self,a,b):return self.mth('ADD',a,b)
    def mul(self,a,b):return self.mth('MULTIPLY',a,b)
    def blend(self,f,a,b,mode='MIX',label=''):return self.n('MixRGB',f,a,b,blend_type=mode,label=label).outputs[0]
    def vec(self,op,*args):return self.n('VectorMath',*args,operation=op).outputs[0]
    def axis(self,x):return self.n('SeparateXYZ',x).outputs
    def plane(self,x,y,z=0):return self.n('CombineXYZ',x,y,z).outputs[0]
    def rng(self,x,a,b,c=0,d=1):
        n=self.n('MapRange',x,a,b,c,d,clamp=True)
        return n.outputs[0]
    def noise(self,p,scale,detail=4,rough=.56,dist=.2):
        n=self.n('TexNoise',p)
        for k,v in [('Scale',scale),('Detail',detail),('Roughness',rough),('Distortion',dist)]:n.inputs[k].default_value=v
        return n.outputs[0]
    def ramp(self,x,values,label=''):
        n=self.n('ValToRGB',x,label=label)
        c=n.color_ramp
        c.interpolation='EASE'
        for i,(a,b) in enumerate(values):
            t=c.elements[i] if i<2 else c.elements.new(a)
            t.position=a
            t.color=col(b) if isinstance(b,str) else b
        return n.outputs[0]
    def bump(self,inlet,strength,depth):
        n=self.n('Bump')
        for k,v in [('Height',inlet),('Strength',strength),('Distance',depth)]:self.link(v,n.inputs[k])
        self.link(n.outputs[0],self.b.inputs['Normal'])
        return n.outputs[0]
    def mixs(self,f,a,b):return self.n('MixShader',f,a,b).outputs[0]
    def finish(self,x):self.link(x,self.out.inputs['Surface'])
    def arrange(self):
        depth={}
        def place(n,k):
            if n in depth and depth[n]>=k:return
            depth[n]=k
            for slot in n.inputs:
                for edge in slot.links:place(edge.from_node,k+1)
        place(self.out,0)
        level={}
        for n,d in depth.items():
            y=level.get(d,0)
            n.location=(1500-310*d,-y)
            level[d]=y+{'BSDF_PRINCIPLED':1070,'TEX_NOISE':540,'TEX_VORONOI':590,'VALTORGB':340,'VALUE':160,'MAP_RANGE':420}.get(n.type,320)
        for n in self.ns:
            if n not in depth:n.location=(1900,-level.get(-1,0));level[-1]=level.get(-1,0)+400
def toggle(name,val):
    hit=0
    for m in M:
        if m.use_nodes and name in m.node_tree.nodes:
            m.node_tree.nodes[name].outputs[0].default_value=val
            hit+=1
    if not hit:raise KeyError(name)
    return hit
def save(path,shot='B'):
    if path.exists():raise FileExistsError(path)
    S.camera=O['Cam_'+shot]
    S.render.filepath='//SC_Tide.png'
    S.frame_set(52)
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                sp=a.spaces.active
                sp.overlay.show_overlays=False
                sp.region_3d.view_perspective='CAMERA'
                sp.region_3d.view_camera_zoom=0
                sp.clip_end=650
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    print('已保存独立版本',path.name,flush=True)