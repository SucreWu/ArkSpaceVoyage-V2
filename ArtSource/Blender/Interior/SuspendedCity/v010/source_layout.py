"""在全新工程中保存装配前状态，不改原始 v009 工程。"""
from buffer import *
target=SRC/'dawn_source.json'
if target.exists():raise FileExistsError('该目录已有导入基准，不覆盖')
assert (BASE/'Tools'/'dawn_parts.py').exists()
v=read(SURVEY/'layout.json')
assert len(v['actors'])==48
assert all(not a['mesh'].startswith('SM_DS_') for a in v['actors'])
write(target,dict(sha=sha(SURVEY/'layout.json'),layout=v))
print('已保存导入前的装配表')
