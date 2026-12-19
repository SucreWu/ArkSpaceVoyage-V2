"""在独立后台进程回读早餐亭。只计算刚体位移，不更改母版或调用制作脚本。"""

import hashlib
import json
from pathlib import Path
import sys
from collections import Counter

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / 'Saved' / 'Cabin' / 'SuspendedCity' / HERE.name
ZERO = np.zeros(3)
LIFT = np.array([0., 0., .003])
EPS = .00001
STEPS = 40


def mm(m):
    return round(float(m) * 1000, 3)


class Shape:
    """对修改器求值后，将网格缓存为世界坐标和每个三角形的轴对齐边界。"""

    def __init__(self, obj, deps):
        ev = obj.evaluated_get(deps)
        data = ev.to_mesh()
        try:
            data.calc_loop_triangles()
            self.v = np.array([ev.matrix_world @ v.co for v in data.vertices], dtype=float)
            self.f = np.array([t.vertices[:] for t in data.loop_triangles], dtype=np.int32)
            if not self.f.size:
                raise ValueError('物件没有可检查的三角面 ' + obj.name)
            tri = self.v[self.f]
            self.lo, self.hi = self.v.min(0), self.v.max(0)
            self.a, self.b = tri.min(1), tri.max(1)
        finally:
            ev.to_mesh_clear()

    def bvh(self, delta):
        return BVHTree.FromPolygons((self.v + delta).tolist(), self.f.tolist(), all_triangles=True)


def read_scene():
    sc = bpy.context.scene
    if abs(sc.unit_settings.scale_length - 1) > 1e-7:
        raise ValueError('米制场景单位不符')
    sc.frame_set(52)
    deps = bpy.context.evaluated_depsgraph_get()
    db, skip = {}, Counter()
    for obj in sc.objects:
        if obj.type in {'CAMERA', 'LIGHT', 'EMPTY','ARMATURE'}:
            skip[obj.type] += 1
        elif not obj.visible_get() or obj.hide_render or any(c.name == 'Pose' for c in obj.users_collection):
            skip['隐藏物件及站位代理'] += 1
        else:
            db[obj.name] = Shape(obj, deps)
    return db, skip


def assembly(db, name, field):
    obj = bpy.context.scene.objects[name]
    names = sorted(o.name for o in [obj, *obj.children_recursive])
    if any(n not in db for n in names) or not obj[field]:
        raise ValueError('活动组缺件或行程为空 ' + name)
    return names, float(obj[field])


def inspect_path(db, moving, start, travel, parked, supports):
    """扫掠移动组各零件。只有无法用连续投影判定分离的物件对才做离散表面相交检查。"""
    contact, uncertain, hits = [], [], []
    lower, pair = float('inf'), None
    for name in moving:
        part = db[name]
        lo = part.lo + start + np.minimum(travel, ZERO)
        hi = part.hi + start + np.maximum(travel, ZERO)
        for other, env in db.items():
            if other in moving:
                continue
            offset = parked.get(other, ZERO)
            gap = np.maximum(lo - env.hi - offset, env.lo + offset - hi)
            if gap.max() > lower:
                continue
            # 只认 Z 轴上零深度的预定支承，不能直接排除整块导轨或层板。
            if other in supports and abs(gap[2]) <= EPS and gap[:2].max() < -EPS:
                contact.append([name, other])
                continue
            # 逐个三角面再筛一次，避免将弧玻璃的内部空间算成实心。
            gaps = np.maximum(lo - env.b - offset, env.a + offset - hi)
            bound = np.linalg.norm(np.maximum(gaps, 0), axis=1).min()
            if bound <= EPS:
                # 二、三层盘沿向外翻，整件外包盒会碰到前缘压条。只对这类近邻拆到逐面。
                swept_a = part.a + start + np.minimum(travel, ZERO)
                swept_b = part.b + start + np.maximum(travel, ZERO)
                bound = float('inf')
                for a, b in zip(swept_a, swept_b):
                    if np.maximum(a - env.hi - offset, env.lo + offset - b).max() >= bound:
                        continue
                    gaps = np.maximum(a - env.b - offset, env.a + offset - b)
                    bound = min(bound, np.linalg.norm(np.maximum(gaps, 0), axis=1).min())
                    if bound <= EPS:
                        break
            if bound > EPS:
                if bound < lower:
                    lower, pair = bound, [name, other]
                continue
            uncertain.append([name, other])
            fixed = env.bvh(offset)
            samples = []
            for i in range(STEPS + 1):
                step = start + travel * (i / STEPS)
                if part.bvh(step).overlap(fixed):
                    samples.append(i)
            if samples:
                hits.append({'物件': [name, other], '相交采样序号': samples})
    return {
        '移动件': moving,
        '位移毫米': list(map(mm, travel)),
        '预定支承接触': contact,
        '非支承净距下界毫米': 0 if uncertain else int(lower * 1e6) / 1000,
        '限制件对': uncertain[0] if uncertain else pair,
        '需离散复核的件对': uncertain,
        '相交记录': hits,
    }


def evaluate():
    src = Path(bpy.data.filepath)
    db, skip = read_scene()
    results = {}
    for side in 'LR':
        hatch = 'Case_Hatch_' + side
        group, dy = assembly(db, hatch, 'open_y')
        slide = np.array([0., dy, 0.])
        results[hatch] = inspect_path(db, group, ZERO, slide, {},
                                      {'Case_LowerGuide', 'Case_UpperGuide'})
        parked = {n: slide for n in group}
        for level in range(1, 4):
            tray = 'Case_Tray_' + side + str(level)
            moving, dx = assembly(db, tray, 'withdraw_x')
            shift = np.array([dx, 0., 0.])
            support = {'Case_Rest_0', 'Case_Rest_1'} if level == 1 else {'Case_Deck_' + str(level - 2)}
            results[tray + '_Lift'] = inspect_path(db, moving, ZERO, LIFT, parked, support)
            result = inspect_path(db, moving, LIFT, shift, parked, set())
            # 用最靠前的随盘点与柜体最后缘核对是否完全抽离。
            edge = min(o.lo[0] + parked.get(n, ZERO)[0] for n, o in db.items()
                       if n.startswith('Case_') and n not in moving)
            result['抽出后越过柜背毫米'] = mm(edge - max(db[n].hi[0] for n in moving) - dx)
            results[tray + '_Pull'] = result
    unresolved = sum(len(t['需离散复核的件对']) for t in results.values())
    hits = sum(len(t['相交记录']) for t in results.values())
    return {
        '母版': src.name,
        '母版SHA256': hashlib.sha256(src.read_bytes()).hexdigest(),
        '脚本SHA256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'Blender': bpy.app.version_string,
        '帧': 52,
        '计入物件': len(db),
        '其中柜外物件': sum(not n.startswith('Case_') for n in db),
        '排除': dict(skip),
        '方法': [
            '从第 52 帧的评估网格取世界坐标。每次仅将一扇后门移到开位，另一扇保持闭合。每只托盘均单独抬高 3 毫米再沿负 X 抽出，其余托盘留在原位。',
            '活动件连同全部子件按物件属性平移。逐件扫过完整直线行程，用外包盒与整亭其余物件的三角面外包盒求保守净距下界，未分离时将活动件也细分到逐面计算，单位为毫米，下界向下取至千分位。',
            '导向和起盘承托处仅在竖向相切误差不超过 0.01 毫米时按预定接触记录。抬升时的净距下界不含起点承托，抽出时重新计入承托。',
            f'无法分离的件对才用三角面树复核，含起终点共 {STEPS+1} 个等距采样，序号从 0 开始。下界为零时不能据此证明全行程无干涉。'
        ],
        '简化与盲区': [
            '仅评估所列直线刚体行程与其余静止网格。未检查同步开门、多盘同时抽取、各活动组内部、静态物件相互之间或其他帧。',
            '检查对象是表面间距，未检查起始姿态完全包覆。外包盒距离是保守下界，实际最小面距待测。离散相交法可能漏掉采样间的碰撞或共面重叠。',
            '已计入交接站位，未模拟员工改握餐盘、制造公差、受力、摩擦、变形、烘焙品滑动及取盘后的转身。不能据此判定操作可达性或美术验收。'
        ],
        '行程数': len(results),
        '需离散复核件对数': unresolved,
        '相交件对数': hits,
        '各行程': results
    }


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('必须在独立后台进程中先打开早餐亭母版')
    name, = sys.argv[sys.argv.index('--') + 1:]
    if Path(name).name != name or not name.endswith('.json'):
        raise ValueError('请仅传入 JSON 文件名')
    record = evaluate()
    with (OUT / name).open('x', encoding='utf-8') as f:
        json.dump(record, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    print('展柜复核完成', OUT / name, '相交件对', record['相交件对数'])


if __name__ == '__main__':
    main()