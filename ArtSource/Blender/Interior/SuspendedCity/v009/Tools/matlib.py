"""UE 编辑器材质图构建。母材质共享同样的参数名，关卡通过动态实例切换单一变量。"""
from assets import *
M=u.MaterialEditingLibrary
PROP=u.MaterialProperty
OUT='/Game/D07/Materials'
def tex(name):
    obj=lib.load_asset('/Game/D07/Textures/'+name)
    if not obj:raise ValueError('找不到纹理 '+name)
    return obj
def make(name,klass,factory):
    path=OUT+'/'+name
    mat=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,OUT,klass,factory())
    if not mat:raise RuntimeError('新建材质失败 '+name)
    return mat

class Graph:
    def __init__(self,name,lit=False,sides=False,alpha='',skin=False):
        self.key=name
        self.mat=make(name,u.Material,u.MaterialFactoryNew)
        M.delete_all_material_expressions(self.mat)
        self.nodes={}
        self.ix=0
        self.mat.set_editor_property('two_sided',sides)
        self.mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT if lit else u.MaterialShadingModel.MSM_UNLIT)
        self.mat.set_editor_property('blend_mode',getattr(u.BlendMode,'BLEND_'+(alpha or 'OPAQUE')))
        if alpha=='MASKED':self.mat.set_editor_property('opacity_mask_clip_value',.48)
        if skin:M.set_material_usage(self.mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    def add(self,kind,**props):
        i=self.ix
        self.ix+=1
        node=M.create_material_expression(self.mat,getattr(u,'MaterialExpression'+kind),-1600+(i//12)*320,(i%12-5)*230)
        for k,v in props.items():node.set_editor_property(k,v)
        return node
    def input(self,key):
        if key in self.nodes:return self.nodes[key]
        src={'PointWS':'WorldPosition','FaceWS':'PixelNormalWS','Sight':'CameraVectorWS','Paint':'VertexColor','Axial':'VertexNormalWS'}
        if key in src:
            obj=self.add(src[key])
        elif key=='FieldT':
            obj=self.add('TextureObject',texture=tex('T_Swell'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        elif key in ('UVa','UVb'):
            obj=self.add('TextureCoordinate',coordinate_index=int(key=='UVb'))
        elif key=='TintA':
            return self.input('Paint'),'A'
        elif key=='Phase':
            obj=self.add('VectorParameter',parameter_name='Phase',default_value=u.LinearColor(0.,0.,0.,0.))
        else:
            obj=self.add('ScalarParameter',parameter_name=key,default_value=1. if key in ('Caus','Pane','Crown','Trans') else 0.)
        self.nodes[key]=obj
        return obj
    def connect(self,source,target,pin):
        n,output=source if isinstance(source,tuple) else (source,'')
        if not M.connect_material_expressions(n,output,target,pin):
            raise RuntimeError('引脚连接失败 '+str(n)+' / '+output+' → '+pin)
    def output(self,source,name):
        node,pin=source if isinstance(source,tuple) else (source,'')
        if not M.connect_material_property(node,pin,getattr(PROP,'MP_'+name)):
            raise RuntimeError('输出连接失败 '+self.key+' / '+name+' / '+pin)
    def code(self,title,keys,code,n=3):
        pins=[];keys=keys.split()
        for key in keys:
            p=u.CustomInput()
            p.set_editor_property('input_name',key)
            pins.append(p)
        node=self.add('Custom',description=title,inputs=pins,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(n)))
        for key in keys:self.connect(self.input(key),node,key)
        return node
    def sample(self,key,ref):
        kind={'Base':'COLOR','ORM':'MASKS','Normal':'NORMAL'}[key]
        node=self.add('TextureSampleParameter2D',parameter_name=key+'Map',texture=tex(ref['name']),sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
        self.connect(self.input('UVa' if ref['uv']==0 else 'UVb'),node,'UVs')
        self.nodes[key+'Value']=node
        return node
    def done(self):
        M.layout_material_expressions(self.mat)
        M.recompile_material(self.mat)
        save(self.mat)
        u.log('写入材质 '+self.key)
        return self.mat

def instance(name,master,props):
    inst=make(name,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew)
    M.set_material_instance_parent(inst,master)
    for key in ['Base','Normal','ORM']:
        if key in props:
            M.set_material_instance_texture_parameter_value(inst,key+'Map',tex(props[key]['name']))
    M.update_material_instance(inst)
    save(inst)

def glow(g,title,keys,code):
    g.output(g.code(title,keys,code),'EMISSIVE_COLOR')
def offset(g,title,keys,code):
    g.output(g.code(title,keys,code),'WORLD_POSITION_OFFSET')
def opacity(g,keys,code):
    g.output(g.code('局部透射',keys,code,1),'OPACITY')

def solid(g,base,rough,metal=0.):
    g.output(base,'BASE_COLOR')
    g.output(g.add('Constant',r=float(rough)) if isinstance(rough,(float,int)) else rough,'ROUGHNESS')
    g.output(g.add('Constant',r=float(metal)) if isinstance(metal,(float,int)) else metal,'METALLIC')
