"""按交付表逐份独立重开，不渲染或保存。核对外链、打包纹理、机位、单位和可见实例。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
def resources():
    # 先看使用者能否随文件取得图像，再检查链接库和其他外部依赖。
    images={}
    for obj in bpy.data.images:
        if obj.type in ('RENDER_RESULT','COMPOSITING') or obj.source in ('GENERATED','VIEWER'):continue
        packs=[]
        for p in obj.packed_files:
            raw=p.packed_file.data
            packs.append([len(raw),hashlib.sha256(raw).hexdigest()])
        linked=not packs
        path=Path(bpy.path.abspath(obj.filepath,library=obj.library))
        images[obj.name]=[obj.source,list(obj.size),packs,linked and path.exists(),bool(linked and obj.users>0)]
    ext=sorted({str(p)for p in bpy.utils.blend_paths(absolute=True,packed=False,local=False)if p})
    return dict(图像=images,图像数=len(images),内嵌图像=sum(bool(v[2])for v in images.values()),外部图像=[k for k,v in images.items()if v[-1]],外链库=[v.name for v in bpy.data.libraries],未打包路径=ext,未找到路径=[v for v in ext if not Path(v).is_file()])
def audit(src):
    path=src.resolve(strict=True)
    assert path.parent.parent==SRC.parent and path.suffix=='.blend'
    before=sha(path)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    assert Path(bpy.data.filepath)==path
    ext=resources()
    cams={k:[list(row)for row in s.objects['Cam_'+k].matrix_world]for k in 'ABCGDHEFJ'if s.objects.get('Cam_'+k)}
    bounds={}
    for k,q in cams.items():
        diff=np.max(np.abs(np.array(q)-np.asarray(SURVEY['相机']['Cam_'+k]['矩阵'])))
        bounds[k]=[float(diff),round(math.degrees(s.objects['Cam_'+k].data.angle_x),6)]
    pieces=[o for o in s.objects if o.type=='MESH'and o.get('piece')]
    rendered=[o for o in pieces if not o.hide_render]
    wrong=[o.name for o in pieces if o.matrix_world.to_3x3().determinant()<=0]
    assert sha(path)==before
    record=dict(文件=path.relative_to(ROOT).as_posix(),摘要=before,场景=s.name,系统=s.unit_settings.system,比例=s.unit_settings.scale_length,相机=s.camera.name if s.camera else None,帧=s.frame_current,帧率=s.render.fps/s.render.fps_base,物件数=len(s.objects),玩家机位矩阵误差与水平视角=bounds,资源=ext,交换件=len(pieces),可见交换件=len(rendered),可见首级面数=sum(len(o.data.polygons)for o in rendered),反向交换件=wrong)
    print(path.name,ext['图像数'],ext['内嵌图像'],ext['外链库'],len(ext['未打包路径']),s.name,record['相机'],len(pieces),len(rendered),len(wrong),flush=True)
    return record
def run(tag,*files):
    assert bpy.app.background and not bpy.data.filepath and not(EV/(tag+'.json')).exists()
    rows={key:audit(SRC.parent/(key+'.blend'))for key in files}
    report=dict(环境='Windows Blender '+bpy.app.version_string,方法='独立后台逐份打开现有交付母版，禁止脚本自动执行与窗口布局载入。核对文件摘要、可见交换件、实际打包字节和基础相机矩阵，不回存。',记录=rows)
    rec(EV/(tag+'.json'),report)
if __name__=='__main__':
    import math
    run(*sys.argv[sys.argv.index('--')+1:])