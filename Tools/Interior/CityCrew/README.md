# 悬海城早餐亭与客梯复验

工程使用 UE 5.8.4。餐袋和两个角色共享 24 Hz、288 帧的场景时间轴。网格上的 UArkCrewPose 保存相对父骨骼的局部变换，常量通道只保存一个值。运行中不再打开独立的双人动画映射块。原版的 People 目录仍是编辑器动作源，DefaultGame.ini 只把这个目录排除在烹饪之外。运行用的 Crew 目录含两件蒙皮和两副骨架，合计不超过 10 MiB。

## 在现有工程复核

1. 编译本工程的 ArkSpaceVoyageEditor，运行 `python -X utf8 Tools/Interior/CityCrew/update_plan.py .`。它只读检查场景计划版本、角色路径、动画摘要和资产大小。
2. 用编辑器命令行追加 `-run=pythonscript -script=<本目录的绝对路径>/run_bake.py -ArkCrewVerify -EnablePlugins=PythonScriptPlugin -NullRHI -NoAssetRegistryCache -unattended -nop4`。控制台应有「悬海城早餐亭双人回读通过」。程序对照编辑器源动画，核对层级、参考姿态、整帧与半帧的末端偏差。
3. 使用相邻 CabinRooms 目录的 run_ue.ps1 执行 `-Script check_route.py -Tag CrewProof`。在移动预览中步行到早餐亭，对比手掌与纸袋的运动，再从 D08 前方和两侧门禁位置检查往返。测试不传送相机。若指定 CREW_BASELINE=1，应使用 1.0.19 代码和原版资产副本运行基线测试，运行新版前移除此变量。用 `python check_motion.py 旧批次目录 新批次目录` 比对记录。测试要求纸袋轨迹和递接双手的偏差分别小于 0.01 和 0.5 毫米。
4. 运行原版完整打包脚本和 CabinRooms/verify_ship.py。回读安装包中的场景计划、角色与动作来源、映射块、入口、材质依赖及签名。独立检查安卓冷启动、连续进出和回城的日志与实拍。

## 从母版重新制作

请在保留原始 People、沿用本版源码且场景计划仍为第 1 版的新工程副本里操作。使用空的 Crew 输出位置。装配命令不覆盖已有资产。请保留现有工作工程与来源文件。

- SC_LIGHT 指向 ArtSource/Blender/Interior/SuspendedCity/v007/SC_Light.blend。SC_CREW_DIR 指向新的中间文件目录，运行 `blender -b --factory-startup --python-exit-code 1 --python Tools/Interior/CityCrew/prepare_cast.py`。脚本检查母版摘要，按部件保留角色法线、颜色、双通道 UV 和权重，写出两个中间网格与测量记录。
- 在上面的编辑器命令行中用 `-ArkCrewBake` 替换 `-ArkCrewVerify` 一次，成功后重开进程用 `-ArkCrewVerify` 回读。随后运行 `python -X utf8 Tools/Interior/CityCrew/update_plan.py . --write`。脚本只替换两位角色的路径、摘要和计划版本，检查其余 53 个对象与全部时间采样保持一致。
- 修改网格或动作后务必重做完整验证并重新烹饪。不要复用旧资源容器。

## 客梯范围

值班室客梯门位于 X = −8 米，门禁板离中线 1.717 米。在原门槛区域内保持直接返回。如果在 3 米内面向客梯，且脚下和视线落点距中线均小于 2.15 米，也显示右下角「返回悬海城」。从侧面看向墙壁不会触发扩大区域的按钮。右上角返回操作保持可用。
