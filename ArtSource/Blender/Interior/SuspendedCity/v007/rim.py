"""保留暖色和明度，仅将海面最后一层透明混合比例置零，避免把两种贡献算到一起。"""
from pathlib import Path
import sys,bpy,runpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
g=Graph(M['SC_Tide'])
mix=g.out.inputs[0].links[0].from_node
assert mix.type=='MIX_SHADER'and mix.inputs[2].links[0].from_node.type=='BSDF_TRANSPARENT'
control=mix.inputs[0].links[0].from_node
assert control.operation=='MULTIPLY'and abs(control.inputs[1].default_value-.24)<1.e-5
assert not control.inputs[1].is_linked and len(control.outputs[0].links)==1
data=dict(源=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),透光权重节点=g.ns['Through'].outputs[0].default_value,最终透明乘数=control.inputs[1].default_value,复验值=0,测量='暖色与发光分支不变。保留原始薄沿遮罩，仅将透过率乘数从 0.24 调至 0。同帧、同机位、同采样。')
control.inputs[1].default_value=0
runpy.run_path(str(HERE/'take.py'),run_name='__main__')
with (OUT/'rim.json').open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)