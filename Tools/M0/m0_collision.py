"""用静态简单碰撞体处理机体扫掠，并保留可见网格的逐三角取证射线。"""

import math

import unreal as ue

from m0_assets import REGISTRY


shape = ue.GeometryScriptCollisionGenerationMethod
trace = ue.CollisionTraceFlag


def set_bridge_hulls(mesh, shapes):
    collision = ue.GeometryScript_Collision
    options = ue.GeometryScriptConvexHullSimplificationOptions(
        simplification_distance_threshold=50.0, min_target_face_count=12
    )
    simplified, _ = collision.simplify_convex_hulls(shapes, options)
    collision.set_simple_collision_of_static_mesh(
        simplified, mesh, ue.GeometryScriptSetSimpleCollisionOptions(emit_transaction=False)
    )


def preserve_bridge(mesh, geometry, bridge):
    start, tip = bridge
    steps = math.ceil((tip - start).length() / 125)
    centers = [start + (tip - start) * (i / steps) for i in range(steps + 1)]
    collision = ue.GeometryScript_Collision
    allowed = ue.NavigableConvexDecompositionOptions(
        min_radius=220, tolerance=35, custom_navigable_positions=centers
    )
    detailed = collision.compute_navigable_convex_decomposition(geometry, allowed)
    # 半径 248 cm 的保护球以最多 125 cm 间隔覆盖桥中线，截面内完整容纳 220 cm 的扫掠球。
    protected = collision.conv_sphere_array_to_geometry_script_sphere_covering(
        [ue.Sphere(center=p, w=248) for p in centers]
    )
    merge = ue.GeometryScriptMergeSimpleCollisionOptions(max_shape_count=36, precomputed_negative_space=protected)
    shapes, _ = collision.merge_simple_collision_shapes(detailed, merge)
    set_bridge_hulls(mesh, shapes)


def build_shapes(mesh, role, bridge):
    name = mesh.get_name()
    use_surface_hulls = name in ("V7_LoadHull", "V7_Armor", "V7_Corridor", "V7_Dock06")
    if (role == "E04_Moonship" and not use_surface_hulls) or name == "E06_RidgeTrace":
        # 把装甲和舱廊等离散零件作为整体分解，避免按每个铆钉或面片生成物理体。
        editor = ue.get_default_object(ue.StaticMeshEditorSubsystem)
        hull_count = 6 if name == "E06_RidgeTrace" else 24
        if not editor.set_convex_decomposition_collisions(mesh, hull_count, 16, 120000):
            raise RuntimeError("凸包分解失败：" + name)
        return
    geometry, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        mesh, ue.DynamicMesh(), ue.GeometryScriptCopyMeshFromAssetOptions(), ue.GeometryScriptMeshReadLOD()
    )
    if outcome != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("无法读取扫掠代理的几何：" + name)
    if name in ("V7_LoadHull", "V7_Armor", "V7_Corridor"):
        preserve_bridge(mesh, geometry, bridge)
        return
    # GLB 的法线与材质接缝可能拆开相邻顶点，合并同位边后按独立冰块制作形状。
    ue.GeometryScript_MeshRepair.weld_mesh_edges(geometry, ue.GeometryScriptWeldEdgesOptions(tolerance=0.001))
    options = ue.GeometryScriptCollisionFromMeshOptions()
    options.emit_transaction = False
    options.method = shape.ALIGNED_BOXES
    if name == "V7_Dock06":
        # 对接口需保留真实分件端面；全舰体素的精度不足以固定桥头间隙。
        options.method = shape.CONVEX_HULLS
        options.convex_hull_target_face_count = 40
    elif name == "Body_IceDust":
        options.method = shape.MINIMAL_SPHERES
    elif name == "Body_MainSealed":
        options.method = shape.CONVEX_HULLS
        options.convex_hull_target_face_count = 28
    ue.GeometryScript_Collision.set_static_mesh_collision_from_mesh(geometry, mesh, options)


def configure_collision(mesh, role, bridge=None):
    name = mesh.get_name()
    setup = mesh.get_editor_property("body_setup")
    if role == "SurveySurface":
        if setup.get_editor_property("collision_trace_flag") == trace.CTF_USE_SIMPLE_AND_COMPLEX:
            return
        mesh.modify()
        setup.set_editor_property("collision_trace_flag", trace.CTF_USE_SIMPLE_AND_COMPLEX)
    else:
        mesh.modify()
        build_shapes(mesh, role, bridge)
        setup = mesh.get_editor_property("body_setup")
        flag = trace.CTF_USE_SIMPLE_AS_COMPLEX if role == "BodyBarrier" else trace.CTF_USE_SIMPLE_AND_COMPLEX
        setup.set_editor_property("collision_trace_flag", flag)
        shapes = setup.get_editor_property("agg_geom")
        count = sum(len(shapes.get_editor_property(prop)) for prop in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems"))
        if count < 1:
            raise RuntimeError("扫掠代理没有简单形状：" + name)
        ue.log(f"机体扫掠代理 {name} 已生成 {count} 个简单形状。")
    if not REGISTRY.save_loaded_asset(mesh, False):
        raise RuntimeError("碰撞配置保存失败：" + name)
