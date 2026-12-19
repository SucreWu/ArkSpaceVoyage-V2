"""只补入独立样段的世界位移包围盒，重开后按网格边界回读。"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from assets import *
def extend():
    margins={'SM_CT_Ocean':65.,'SM_SC_Wave_Near':65.,'SM_SC_Wave_Far':65.,'SM_FX_Lip':65.,
             'SM_FX_Shoal':450.,'SM_SC_Arbor':65.,'SM_SC_Pool':10.}
    report={}
    for key,d in margins.items():
        mesh=lib.load_asset('/Game/D07/Meshes/'+key)
        if not mesh:raise RuntimeError('待检查动态边界资源不存在 '+key)
        changes=False
        for name in ('positive_bounds_extension','negative_bounds_extension'):
            ext=mesh.get_editor_property(name)
            if min(ext.x,ext.y,ext.z)<d:
                mesh.set_editor_property(name,u.Vector(d,d,d))
                changes=True
        if changes:save(mesh)
        report[key]=[min(getattr(mesh.get_editor_property(name),axis) for name in ('positive_bounds_extension','negative_bounds_extension')) for axis in ('x','y','z')]
        if min(report[key])<d-.001:raise RuntimeError('扩展边界未覆盖形变 '+key)
        u.log('动态边界 '+key+' 厘米 '+str(report[key]))
    audit()
    (inp/'bounds.json').write_text(json.dumps(report,indent=2),'utf-8')
if __name__=='__main__':
    extend()
