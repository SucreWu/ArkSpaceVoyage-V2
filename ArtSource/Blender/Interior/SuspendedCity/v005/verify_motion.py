"""后台重开早餐亭母版，逐帧核对卷帘和员工门。仅读取场景，报告独占创建。"""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / 'Saved' / 'Cabin' / 'SuspendedCity' / HERE.name
EPS = .000003
STOPS = (1, 49, 97, 145, 193)
SCENE = bpy.context.scene


def targets():
    """只在明确禁用脚本的独立进程中运行，限制输出目录和文件名。"""
    if (not bpy.app.background or not bpy.data.filepath or '--disable-autoexec' not in sys.argv
            or bpy.context.preferences.filepaths.use_scripts_auto_execute):
        raise RuntimeError('请在关闭自动执行的后台进程重开母版')
    source = Path(bpy.data.filepath).resolve()
    name, = sys.argv[sys.argv.index('--') + 1:]
    if Path(name).name != name or not name.endswith('.json') or ':' in name:
        raise ValueError('只接受不带目录的 JSON 文件名')
    dest = OUT / name
    if dest.exists():
        raise FileExistsError(dest)
    return source, dest


def inventory():
    """读取实际可见对象和已烘焙的动作，不依赖任何建模模块。"""
    groups, excluded = {}, Counter()
    roll, door = set(), set()
    for o in SCENE.objects:
        tags = {c.name for c in o.users_collection}
        if o.type not in {'MESH', 'CURVE'}:
            excluded[o.type] += 1
        elif tags & {'00_Station', '01_Studio', 'Pose'} or not o.visible_get() or o.hide_render:
            excluded['、'.join(sorted(tags))] += 1
        else:
            groups[o.name] = sorted(tags)[0]
            if o.animation_data and o.animation_data.action:
                if o.name.startswith('Roll_'):
                    roll.add(o.name)
                elif o.name.startswith('Door_'):
                    door.add(o.name)
                else:
                    raise RuntimeError('需另行定义运动检查范围 ' + o.name)
    required = {'Roll_Seal','Roll_Drum','Roll_Bar','Door_Leaf','Door_Pull','Door_Grip',
                'Bag_Body','Counter_Top','Door_Seal','Door_Seal.001'}
    required.update(f'Roll_Slat_{j:03d}' for j in range(1,91))
    if required.difference(groups) or not roll or not door:
        raise RuntimeError('检查对象不全 ' + str(required.difference(groups)))
    return groups, excluded, roll, door


class Solid:
    """使用含倒角的评估后网格，管线和弯把等曲线先在内存取实体。"""
    def __init__(self, name, graph):
        o = SCENE.objects[name].evaluated_get(graph)
        curve = o.type == 'CURVE'
        d = o.to_mesh() if curve else o.data
        try:
            self.points = [o.matrix_world @ v.co for v in d.vertices]
            self.faces = [p.vertices[:] for p in d.polygons]
        finally:
            if curve:
                o.to_mesh_clear()
        coords = tuple(zip(*self.points))
        self.lo = tuple(map(min,coords))
        self.hi = tuple(map(max,coords))
        self._tree = None

    @property
    def tree(self):
        if self._tree is None:
            self._tree = BVHTree.FromPolygons(self.points, self.faces)
        return self._tree

    def envelops(self, other):
        """小件完全陷入封闭实体时可能没有表面交线。再用三个方向的奇偶穿面数核实。"""
        if any(self.lo[k] > other.lo[k]+EPS or self.hi[k] < other.hi[k]-EPS for k in range(3)):
            return False
        p = other.points[0]
        if self.tree.find_nearest(p)[3] < EPS:
            return False
        votes = 0
        for axis in ((1,.237,.173),(-.371,1,.131),(.279,-.137,1)):
            d = Vector(axis).normalized()
            start = p
            for i in range(128):
                hit = self.tree.ray_cast(start,d)[0]
                if hit is None:
                    votes += i % 2
                    break
                start = hit + d*(2*EPS)
        return votes >= 2


def ranges(frames):
    result = []
    for f in frames:
        if not result or result[-1][1]+1 != f:
            result.append([f,f])
        else:
            result[-1][1] = f
    return result


class Checks:
    """按组批量剔除相隔的包围盒，逐对求交，另记各组最小包围盒距离下界。"""
    def __init__(self, groups, roll, door):
        self.names = list(groups)
        idx = {name:k for k,name in enumerate(self.names)}
        shutter = {name for name in groups if name.startswith('Roll_')}
        fixed = shutter-roll
        rest = set(groups)-shutter-door
        self.batches = []
        self.counts = {}
        self.lower = {}
        self.hits = defaultdict(list)
        self.cases = Counter()
        self.bad_frames = set()

        def batch(tag,pairs,once=False):
            pairs = sorted(pairs)
            if not pairs:
                return
            ij = np.array([(idx[u],idx[v]) for u,v in pairs],dtype=np.int32)
            self.batches.append((tag,ij[:,0],ij[:,1],once))
            self.counts[tag] = dict(每帧组合=len(pairs),检查帧数=1 if once else 193,网格复查次数=0)

        batch('卷帘静件内部',combinations(sorted(fixed),2),True)
        batch('卷帘动件内部',combinations(sorted(roll),2))
        batch('卷帘动件对本体静件',product(roll,fixed))
        batch('员工门动件内部',combinations(sorted(door),2))
        batch('员工门动件对卷帘',product(door,shutter))
        for key in sorted(set(groups.values())):
            items = {n for n in rest if groups[n]==key}
            batch('卷帘动件对'+key,product(roll,items))
            batch('员工门动件对'+key,product(door,items))

    def sample(self, solids, frame):
        lo = np.asarray([solids[n].lo for n in self.names])
        hi = np.asarray([solids[n].hi for n in self.names])
        for tag,u,v,once in self.batches:
            if once and frame != 1:
                continue
            gap = np.maximum(lo[u]-hi[v],lo[v]-hi[u])
            d2 = np.square(np.maximum(gap,0)).sum(axis=1)
            k = d2.argmin()
            if tag not in self.lower or d2[k] < self.lower[tag][0]:
                self.lower[tag] = (float(d2[k]),frame,self.names[u[k]],self.names[v[k]])
            for j in np.flatnonzero((gap < -EPS).all(axis=1)):
                a,b = self.names[u[j]], self.names[v[j]]
                self.counts[tag]['网格复查次数'] += 1
                x,y = solids[a],solids[b]
                if x.tree.overlap(y.tree):
                    kind = '表面相交'
                elif x.envelops(y) or y.envelops(x):
                    kind = '完整内含'
                else:
                    continue
                self.cases[tag] += 1
                self.bad_frames.add(frame)
                self.hits[(tag,a,b,kind)].append(frame)

    def report(self):
        for tag,(d2,f,a,b) in self.lower.items():
            self.counts[tag].update(最小包围盒间距下界毫米=round(d2**.5*1000,5),
                                    最小值示例=[f,a,b],干涉次数=self.cases[tag])
        return dict(组别=self.counts,干涉次数=sum(self.cases.values()),
                    干涉帧区间=ranges(sorted(self.bad_frames)),
                    明细=[dict(组别=tag,对象=[a,b],类型=kind,帧区间=ranges(frames),次数=len(frames))
                        for (tag,a,b,kind),frames in self.hits.items()])


def run():
    source,dest = targets()
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    SCENE.frame_set(1)
    groups,excluded,roll,door = inventory()
    checks = Checks(groups,roll,door)
    moving = roll | door
    first = {n:SCENE.objects[n].matrix_world.copy() for n in moving}
    solids, stops = {}, {}
    slats = [SCENE.objects[f'Roll_Slat_{j:03d}'] for j in range(1,91)]
    seal = SCENE.objects['Roll_Seal']
    drum = SCENE.objects['Roll_Drum']
    errors = Counter()
    min_k = 1
    fail = []
    last = None
    for f in range(1,194):
        SCENE.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        for n in (groups if f==1 else moving):
            solids[n] = Solid(n,graph)
        checks.sample(solids,f)
        low = solids['Roll_Seal'].lo[2]
        top = solids['Counter_Top'].hi[2]
        slide = SCENE.objects['Door_Leaf'].matrix_world.translation.x
        prev = seal.matrix_world @ Vector((0,0,.055))
        for o in slats:
            m = o.matrix_world
            errors['铰点'] = max(errors['铰点'],(m.translation-prev).length)
            prev = m @ Vector((0,0,.0275))
            min_k = min(min_k,o.scale.z)
        fixed = drum.matrix_world @ Vector((-.078,0,0))
        errors['芯端'] = max(errors['芯端'],(fixed-prev).length)
        errors['门体不同步'] = max(errors['门体不同步'],
            max(abs(SCENE.objects[n].matrix_world.translation.x-slide) for n in door))
        if low < top-EPS or low>2.65+EPS or slide<-EPS or slide>1.13+EPS:
            fail.append([f,'超出收放范围'])
        if last:
            sign = 1 if f<=97 else -1
            if any((curr-old)*sign>EPS for curr,old in zip((low,slide),last)):
                fail.append([f,'运动方向不符'])
        last = (low,slide)
        if f in STOPS:
            sill = min((a.lo[2],n) for n,a in solids.items() if n.startswith('Roll_')
                       and a.lo[1] < 18.15-EPS and a.hi[1] > 13.85+EPS)
            width = solids['Roll_GuideFace_R'].lo[1]-solids['Roll_GuideFace_L'].hi[1]
            jambs = sorted([solids['Door_Jamb'],solids['Door_Jamb.001']],key=lambda a:a.lo)
            door_free = min(jambs[1].lo[0],solids['Door_Leaf'].lo[0])-jambs[0].hi[0]
            stops[f] = dict(窗内卷帘最低处=sill[1],窗内卷帘最低Z=sill[0],导槽间净宽=width,
                            台面Z=top,台面以上开口高=sill[0]-top,卷芯转角弧度=drum.rotation_euler.y,
                            员工门横移=slide,员工门框内未覆盖宽=max(0,door_free))
            target = abs(f-97)/96
            if abs(sill[0]-(1+1.65*target))>EPS or abs(width-4.30)>EPS or abs(top-1)>EPS:
                fail.append([f,'窗口标高或净宽不符'])
            if abs(slide-1.13*target)>EPS:
                fail.append([f,'员工门位置不符'])
    reset = max(abs(x-y) for n,m in first.items()
                for row1,row2 in zip(m,SCENE.objects[n].matrix_world)
                for x,y in zip(row1,row2))
    if reset > EPS or max(errors.values()) > EPS:
        fail.append([193,'复位或同步偏差超限'])
    data = dict(母版=source.name,摘要=sha,
                校验脚本摘要=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                哈希算法='SHA-256',环境=bpy.app.version_string,禁用自动脚本=True,
                帧范围=[1,193],整数帧数=193,单位='长度为米，另标单位的字段除外',
                清单=dict(参与件数=len(groups),按集合=Counter(groups.values()),排除=excluded,
                       卷帘运动数=len(roll),员工门运动件=sorted(door),
                       曲线转网格=[n for n in groups if SCENE.objects[n].type=='CURVE']),
                方法=['重开后取每帧评估网格和世界变换。卷帘静件互查仅首帧，其他静态件之间不作检查。',
                    '运动件与全部可见亭体及互相检查。包围盒任一轴重叠不超过 3 微米时按分离或贴合处理。',
                    '其余用三角面包围体层次结构求交，再用三向射线奇偶投票检查完全内含。下界为零不能判断发生干涉。',
                    '窗口最低点只量净宽内卷帘构件，扣台面后为开口高。铰点间距按中性线节距 27.5 毫米。',
                    '未检查帧间连续扫掠、密封压缩及承载，未包含隐藏人物和递袋姿势。'],
                关键帧=stops,最大偏差米=dict(errors),复位矩阵最大偏差=reset,
                片长最大相对缩量=1-min_k,
                卷芯参数={k:drum[k] for k in ('pitch_m','total_m','open_radius_m','closed_radius_m',
                                              'closed_turns','motion') if k in drum},
                运动异常=fail,碰撞=checks.report(),
                结果='发现异常' if fail or checks.hits else '所检整数帧未见干涉或运动异常')
    if sha != hashlib.sha256(source.read_bytes()).hexdigest():
        raise RuntimeError('检查期间母版已更改，需重新验证')
    with dest.open('x',encoding='utf8') as stream:
        json.dump(data,stream,ensure_ascii=False,indent=2)
    print('机械检查完成',dest,data['结果'],data['碰撞']['干涉次数'],fail,flush=True)


if __name__ == '__main__':
    run()
