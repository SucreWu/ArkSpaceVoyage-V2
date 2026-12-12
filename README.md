# 世代舰漫游 · ArkSpaceVoyage V2

使用 Unreal Engine 5.8 和 C++ 开发的 Android 太空探索游戏。玩家可以在太阳系、银河系与河外星系的 36 个观测站间切换，驾驶月舰沿 12 条深空航线穿行，也可以接管航行、悬停取景，从相册回到拍摄时的位置。

**本仓库公开游戏源码、工程配置、美术生成脚本和验证工具。** 单独克隆可编译 Win64 编辑器模块。完整游戏运行和 Android 打包需要另备 `Content/Voyage`，仓库不包含关卡、二进制美术资源、原始模型、观测原图或预编译安装包。

## 编译源码

在 Windows 上准备 Unreal Engine 5.8、Visual Studio 2022 的 C++ 工具链、Windows SDK、.NET Framework SDK 4.6 或更高版本，以及 PowerShell 7。开发时使用 UE 5.8.4。编译 C++ 模块不需要安装 Blender 或 Python 第三方包。

```powershell
git clone https://github.com/SucreWu/ArkSpaceVoyage-V2.git
Set-Location ArkSpaceVoyage-V2
./Tools/BuildEditor.ps1
```

脚本按 `-EngineRoot`、`UE_ROOT`、Windows 注册表的顺序定位引擎，根目录下应有 `Engine` 子目录。也可以从其他工作目录调用脚本。例如，引擎和仓库放在同一父目录时，在仓库根目录执行下列命令。

```powershell
$env:UE_ROOT = (Resolve-Path '../UE_5.8').Path
./Tools/BuildEditor.ps1 -EngineRoot $env:UE_ROOT
```

首次编译如在 `SwarmInterface` 报找不到 `NetFxSDK`，请检查 Visual Studio 安装器中的 .NET Framework SDK 组件。引擎自带的 .NET SDK 不能替代它。已有 UE AutoSDK 的环境也可以将 `UE_SDKS_ROOT` 指向包含 `HostWin64` 的 SDK 根目录。本项目在独立目录验证时使用了 .NET Framework SDK 4.6.2。

成功后可在 `Binaries/Win64` 找到 `UnrealEditor-ArkSpaceVoyage.dll`。启动地图是 `/Game/Voyage/Maps/E04_Mooring`，对应工程内的 `Content/Voyage/Maps/E04_Mooring.umap`。UE 虚拟路径以 `/Game/` 开头，移动项目时无需改写。

## 阅读代码

| 入口 | 主要职责 |
| --- | --- |
| [ArkCameraPawn.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawn.cpp) | 观测站切换、自由驾驶、环绕相机和照片复拍 |
| [ArkCameraPawnTour.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawnTour.cpp) | 舰体路线、镜头目标、自动航行、暂停和接回航线 |
| [ArkCameraPawnStars.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawnStars.cpp) | 星点数据、局部体积与全景过渡 |
| [ArkSurveySubsystem.cpp](Source/ArkSpaceVoyage/Private/ArkSurveySubsystem.cpp) | 勘察任务、发现记录与相册 |
| [SArkVoyageHUDWidget.cpp](Source/ArkSpaceVoyage/Private/SArkVoyageHUDWidget.cpp) | Slate 界面、航线入口与触控反馈 |
| [Tools](Tools) | 地图构建、资产导入、Android 打包及游戏内回归检查 |
| [ArtSource](ArtSource) | Blender 建模、资产导出及纹理处理脚本 |

## 运行资源与工具

所有工程内路径均相对包含 `ArkSpaceVoyage.uproject` 的目录。下表列出需自行准备的输入。请只使用已取得授权的资源。

| 路径 | 用途 |
| --- | --- |
| `Content/Voyage/` | 游戏运行所需的 UE 资产，包括 [打包配置](Config/DefaultGame.ini) 中的 10 张地图、依赖的网格、材质、贴图和 `StellarCatalog/*.stars` |
| `核心资产/天体/`、`核心资产/宇宙空间场景/` | 重建天体和星空所需的 Blender、GLB 与 VDB 输入 |
| `ArtSource/Blender/`、`ArtSource/Derived/` | 模型母版、纹理及中间产物，与同目录的公开脚本配合使用 |
| `docs/art/` | 部分烘焙脚本引用的分批观测图 |

使用资产脚本时，先查看脚本顶部的输入、输出和依赖。导入或重建关卡会写入本地资源，建议在副本中运行。

- 引用 `bpy` 的脚本在 Blender 内运行。体积烘焙还会用到 OpenVDB 和 NumPy。
- 引用 `unreal` 的脚本在 UE 编辑器的 PythonScriptPlugin 中运行。部分网格复验还需 Geometry Script。
- 离线数据处理和截图分析使用系统 Python 3.11，可按需安装 NumPy、SciPy 和 Pillow。
- 实拍脚本的输出目录由当前 UE 工程或独立用户目录决定。深空复验脚本支持将 `ARK_VIS_DIR` 设为相对工程根目录的路径。运行涉及存档的测试应使用独立的 `-UserDir`。

## Android 打包

补齐运行资源后，准备与引擎匹配的 Android SDK、NDK 和 JDK，设置 `UE_ROOT`、`ANDROID_HOME`、`NDK_ROOT` 和 `JAVA_HOME`。下例生成 ARM64、ASTC 的 Development 测试包。

```powershell
./Tools/M0/BuildAndroid.ps1 `
    -EngineRoot $env:UE_ROOT `
    -AndroidSdk $env:ANDROID_HOME `
    -AndroidNdk $env:NDK_ROOT `
    -JavaHome $env:JAVA_HOME `
    -ArchiveDir 'Saved/Packages/Android'
```

相对归档目录从工程根目录解析。脚本会先检查待打包地图，打包后再读取 APK 中的原生库、地图、材质与星表。只有源码时，缺少地图的提示属于预期行为。

## 许可证

仓库代码采用 [Apache License 2.0](LICENSE)。Unreal Engine、外部工具及单独取得的美术和观测资料各自适用其许可条款。
