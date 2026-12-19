"""用编辑器导入纹理、保存可打包的独立关卡。不会读写正式工程。"""
import unreal as u
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
inp=ROOT/'Input'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
def load(path):
    return json.loads(path.read_text('utf-8-sig'))
index=load(inp/'kit_index.json')

def save(asset):
    if not lib.save_loaded_asset(asset,False):
        raise RuntimeError('资源未保存 '+str(asset))

def new_map():
    level='/Game/Maps/D07Morning'
    if not lib.does_asset_exist(level):
        service=u.get_editor_subsystem(u.LevelEditorSubsystem)
        if not service or not service.new_level(level):
            raise RuntimeError('独立关卡创建失败')
        if not service.save_current_level():
            raise RuntimeError('关卡未保存')
    u.log('独立关卡 '+level)

def import_textures():
    textures=index['textures'].copy()
    textures['T_Swell']={'kind':'Field','size':[1024,1024]}
    path='/Game/D07/Textures'
    batch=[]
    for name,row in textures.items():
        if lib.does_asset_exist(path+'/'+name):
            continue
        task=u.AssetImportTask()
        for key,value in dict(automated=True,replace_existing=False,save=False,filename=str(inp/'Textures'/(name+'.png')),destination_path=path,destination_name=name).items():
            task.set_editor_property(key,value)
        batch.append(task)
    if batch:
        tools.import_asset_tasks(batch)
    results={}
    for name,row in textures.items():
        asset=lib.load_asset(path+'/'+name)
        if not asset:raise RuntimeError('纹理未落盘 '+name)
        kind=row['kind']
        normal=kind=='Normal'
        light=kind=='Base'
        small=kind in ('ORM','Field')
        comp=u.TextureCompressionSettings.TC_NORMALMAP if normal else u.TextureCompressionSettings.TC_MASKS if small else u.TextureCompressionSettings.TC_DEFAULT
        asset.set_editor_property('compression_settings',comp)
        asset.set_editor_property('srgb',light)
        asset.set_editor_property('flip_green_channel',normal)
        if kind=='Field':
            asset.set_editor_property('compression_no_alpha',False)
        save(asset)
        results[name]=dict(srgb=asset.get_editor_property('srgb'),flip=asset.get_editor_property('flip_green_channel'),
            compression=str(asset.get_editor_property('compression_settings')),size=row['size'])
    (inp/'texture_load.json').write_text(json.dumps(results,ensure_ascii=False,indent=1),'utf8')
    u.log('检查纹理完成 '+str(len(results)))

def audit():
    result={}

    for f in sorted((inp/'Geometry').glob('SM_*.d7m')):
        mesh=lib.load_asset('/Game/D07/Meshes/'+f.stem)
        if not mesh:raise RuntimeError('缺少网格 '+f.stem)
        bounds=mesh.get_bounding_box()
        result[f.stem]=dict(slots=[str(m.get_editor_property('material_slot_name')) for m in mesh.get_editor_property('static_materials')],
            triangles=mesh.get_num_triangles(0),vertices=mesh.get_num_vertices(0),
            bounds=[list(map(float,[x.x,x.y,x.z])) for x in (bounds.min,bounds.max)])
    for who in ['Clerk','Guest']:
        char=lib.load_asset('/Game/D07/People/SK_'+who)
        clip=lib.load_asset('/Game/D07/People/AS_'+who)
        if not char or not clip:raise RuntimeError('双人动作资源不齐 '+who)
        result[who]=dict(type=char.get_class().get_name(),anim=clip.get_class().get_name(),duration=float(clip.get_play_length()))
    (inp/'ue_load.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),'utf8')
    u.log('回读网格和动作完成 '+str(len(result)))

if __name__=='__main__':
    new_map()
    import_textures()
    audit()

