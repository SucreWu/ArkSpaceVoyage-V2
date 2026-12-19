"""编辑器命令入口。装配和回读分两个新进程，均不对原蒙皮和动画写盘。"""
import unreal as ue

world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
if world is None:
    raise RuntimeError("无法取得编辑器世界")
ue.SystemLibrary.execute_console_command(world, "ark.CheckCityCrew")
