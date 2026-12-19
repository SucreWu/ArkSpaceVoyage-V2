"""归档本段可编辑件的摘要，输入与评审分列。"""
from pathlib import Path
import hashlib,json
def sha(f):
    with f.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(src.read()).hexdigest()
def write_record(src,stage,files,checks,notes):
    v=src.name
    root=src.parents[4]
    ev=root/'Saved/Cabin/SuspendedCity'/v
    out=root/'ArtSource/Derived/Interior/SuspendedCity'/v
    def ref(f):return {'路径':f.relative_to(root).as_posix(),'字节':f.stat().st_size,'SHA256':sha(f)}
    record={'版本':v,'阶段':stage,'制作':'世代舰漫游 D07 独立美术样板，项目内原创造型和动作，未引入外部模型。','日期':'2026-12-14','来源和授权':'依据用户提供的设计图与同项目上一步资产原创，供本工程修改、派生和评审。概念图不随资产打包。','环境':'Windows、Blender 4.5.16 LTS、Cycles CPU','单位':'米','轴向':'+X 右，+Y 前，+Z 上','文件':[ref(src/f) for f in files],'记录':[ref(ev/f) for f in checks],'说明':notes,'UE移动预览':'待验','真机':'待验'}
    (out/'manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    base=Path(__file__).resolve().parent
    write_record(base,3,['SC_D07_Close.blend','SC_Load02.blend','SC_Entry.blend','SC_Tree.blend','SC_Guard.blend','tree_profiles.json','input.json'],['sight_close.json','clearance.json','walk.json','walk_final.json','fit_02.json','grip02.json','home_close.json','trays_02.json','brew_02.json','mcp_close.json'],'本段不导出移动交付件。入户几何、交接、站位及设备复核按各自说明计数。单跨栏杆在组合版另调整了第三接头。')
