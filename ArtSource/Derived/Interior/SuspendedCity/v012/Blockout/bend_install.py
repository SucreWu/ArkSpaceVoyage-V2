"""在独立 UE 副本中只装配远街的三个分组，不写地图、相机、人物、动画或已有材质。"""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).parent))
from assemble_block import *
def inspect_geometry(name):
    import struct
    sections=[]
    with (inp/'Geometry'/(name+'.d7m')).open('rb') as stream:
        signature,count=struct.unpack('<II',stream.read(8))
        assert signature==0x374d3031
        for _ in range(count):
            text,n,m=struct.unpack('<64sII',stream.read(72))
            slot=text.rstrip(b'\0').decode('ascii')
            xyz=[struct.unpack('<fff60x',stream.read(72)) for j in range(n)]
            collapsed=0
            for j in range(m):
                a,b,c=struct.unpack('<III',stream.read(12))
                if xyz[a]==xyz[b] or xyz[a]==xyz[c] or xyz[b]==xyz[c]:collapsed+=1
            sections.append(dict(slot=slot,triangles=m-collapsed,collapsed=collapsed))
    return sections

def install(label):
    assert ROOT.parent.name=='v012' and ROOT.name=='D07Block'
    assert label.isascii() and label.isalnum()
    index=load(inp/('bend_'+label+'.json'))
    meshes=index['meshes']
    assert set(meshes)=={'Turn','West','East'}
    fixed=inp/'Frozen/Survey'
    for name in ('slots.json','views.json','actions.json'):
        assert load(survey/name)==load(fixed/name),name
    layout=load(fixed/'layout.json')
    for actor in layout['actors']:
        if actor['id'] not in meshes:continue
        b=meshes[actor['id']]
        assert b['original']==actor['mesh'] and b['pivot']==actor['pos']
        assert b['mesh'].startswith('SM_B12_'+label+'_')
        actor['mesh']=b['mesh']
    # v011 的旧倒角中存在两角坐标完全相同的三角形。先核对旧资源的构建结果，再按相同规则逐槽计算。
    totals={}
    for key,m in meshes.items():
        ref=inspect_geometry(m['original'])
        previous=lib.load_asset('/Game/D07/Meshes/'+m['original'])
        assert previous.get_num_triangles(0)==sum(p['triangles'] for p in ref)
        built=inspect_geometry(m['mesh'])
        for rec,raw in zip(built,m['parts']):
            assert raw['triangles']==rec['triangles']+rec['collapsed'] and raw['slot']==rec['slot']
            if rec['slot']=='M_BL_Finish':assert rec['collapsed']==0
        totals[key]=dict(original=ref,expected=built)
        m['parts']=built
    dump(inp/('meshcheck_'+label+'.json'),totals)
    report=assign(meshes)
    order(layout,label)
    assert load(survey/'slots.json')==load(fixed/'slots.json')
    dump(inp/('binding_'+label+'.json'),report)
    u.log('远街体块装配完成 '+label)
if __name__=='__main__':install(os.environ['D07_TEST'])
