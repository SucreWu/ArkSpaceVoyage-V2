"""D07 左梯往返白模。第 1 帧只校准两层开口，实际播放自第 2 帧开始。"""
import bpy


# 帧号、地板顶标高、首层关门比例、上层关门比例。
CYCLE = (
    (1, 0, 0, 0),
    (2, 0, 0, 1),
    (50, 0, 0, 1),
    (86, 0, 1, 1),
    (98, 0, 1, 1),
    (314, 18, 1, 1),
    (326, 18, 1, 1),
    (362, 18, 1, 0),
    (458, 18, 1, 0),
    (494, 18, 1, 1),
    (506, 18, 1, 1),
    (722, 0, 1, 1),
    (734, 0, 1, 1),
    (770, 0, 0, 1),
    (818, 0, 0, 1),
)


def setup():
    """用位置关键帧驱动整个轿厢与两层厅门。建模脚本在另存新文件前调用。"""
    scene = bpy.context.scene
    parts = [o for o in scene.objects if o.get("role") in {"car", "cab", "liftDoor"}]
    if sum(o.get("role") == "car" for o in parts) != 1 or sum(o.get("role") == "liftDoor" for o in parts) != 4:
        raise ValueError("左梯缺少独立轿底或四扇厅门")
    scene.frame_set(1)
    for obj in parts:
        door = obj.get("role") == "liftDoor"
        if door:
            # 网格原点都在世界零点，根据原始网格判定层与开合方向。
            level = 3 if min(v.co.z for v in obj.data.vertices) > 9 else 2
            stroke = -1.45 if min(v.co.y for v in obj.data.vertices) > 6 else 1.45
        for row in CYCLE:
            obj.location = (0, stroke * row[level], 0) if door else (0, 0, row[1])
            obj.keyframe_insert(data_path="location", frame=row[0])
        for curve in obj.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "CONSTANT" if point.co.x == 1 else "SINE"
                if point.co.x > 1:
                    point.easing = "EASE_IN_OUT"
    scene.frame_start = 2
    scene.frame_end = CYCLE[-1][0]
    scene.render.fps = 24
    scene.render.fps_base = 1
    scene.frame_set(2)
