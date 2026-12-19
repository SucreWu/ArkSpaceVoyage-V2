<#
.SYNOPSIS
核查已安装的 Development APK 在指定安卓设备上的图形后端、原生模块和所选关卡。
.EXAMPLE
.\Tools\M0\VerifyAndroidRhi.ps1 -Serial R58XXXXXXXX -Backend Vulkan -Adb (Join-Path $env:ANDROID_HOME 'platform-tools/adb.exe')
.EXAMPLE
.\Tools\M0\VerifyAndroidRhi.ps1 -Serial R58XXXXXXXX -Backend OpenGL
.EXAMPLE
.\Tools\M0\VerifyAndroidRhi.ps1 -Serial R58XXXXXXXX -Backend Vulkan -Map M0_RigCheck
.NOTES
脚本会用 am start -S 冷启目标应用一次。运行前可用 adb devices -l 查看序列号。
省略 -Map 时按项目默认入口启动并验收 E04_Mooring。显式指定地图时，将其 UE 包路径作为启动 URL。
Vulkan 请求使用 -detectvulkan；驱动或设备配置可能选择 OpenGL，此时 Vulkan 核验会失败。
#>
param(
    [Parameter(Mandatory)][string]$Serial,
    [Parameter(Mandatory)][ValidateSet('Vulkan', 'OpenGL')][string]$Backend,
    [string]$Adb = 'adb',
    [ValidateRange(1, 600)][int]$TimeoutSeconds = 120,
    [ValidateSet('E04_Mooring', 'E06_Ridge', 'K09_IceField', 'M0_RigCheck', IgnoreCase = $false)]
    [string]$Map = 'E04_Mooring'
)

$ErrorActionPreference = 'Stop'
$package = 'com.arkspacevoyage.v2'
$launchFlag = if ($Backend -eq 'Vulkan') { '-detectvulkan' } else { '-OpenGL' }
$mapPath = "/Game/Voyage/Maps/$Map"
$ueCommandLine = if ($PSBoundParameters.ContainsKey('Map')) { "$mapPath $launchFlag" } else { $launchFlag }
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$run = Join-Path $projectRoot ("Saved/M0Checks/Android-$Backend-$Map-" + [guid]::NewGuid().ToString('N'))
$state = & $Adb -s $Serial get-state
if ($LASTEXITCODE -ne 0 -or "$state".Trim() -ne 'device') { throw "所选设备尚未连接或未授权：$Serial" }
$apkPaths = & $Adb -s $Serial shell pm path $package
if ($LASTEXITCODE -ne 0 -or -not ($apkPaths -match '^package:')) { throw "设备 $Serial 未找到已安装的 $package" }
New-Item -ItemType Directory -Path $run | Out-Null
$packageInfo = & $Adb -s $Serial shell dumpsys package $package
if ($LASTEXITCODE -ne 0) { throw "读取安装包信息失败：$package" }
@("设备序列号：$Serial", "包名：$package", "目标地图：$mapPath", "请求参数：$ueCommandLine") + @($apkPaths) +
    ($packageInfo | Select-String 'versionCode=|versionName=|primaryCpuAbi=' | ForEach-Object { $_.Line.Trim() }) |
    Set-Content -Encoding utf8 -LiteralPath (Join-Path $run 'package.txt')

# 仅保留本次冷启之后、当前包主进程的日志，避免历史启动记录被误当作本次证据。
$deviceTime = & $Adb -s $Serial shell date '+%s'
if ($LASTEXITCODE -ne 0 -or "$deviceTime".Trim() -notmatch '^\d+$') { throw '读取设备时钟失败。' }
$startedAt = [long]"$deviceTime".Trim()
# 外层双引号供 PowerShell 使用，内层单引号交给设备 shell，使地图和后端参数组成同一条字符串 extra。
$launch = & $Adb -s $Serial shell am start -S -W -n "$package/com.epicgames.unreal.GameActivity" --es cmdline "'$ueCommandLine'"
$launchOk = $LASTEXITCODE -eq 0 -and ($launch -match '^Status:\s*ok\s*$')
$launch | Set-Content -Encoding utf8 -LiteralPath (Join-Path $run 'launch.txt')
if (-not $launchOk) { throw "安卓 Activity 启动失败，详见 $run" }

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$processLog = Join-Path $run 'game.log'
do {
    $appPid = & $Adb -s $Serial shell pidof -s $package
    if ($LASTEXITCODE -eq 0 -and "$appPid".Trim() -match '^\d+$') {
        # adb 输出 UTF-8，Windows PowerShell 默认可能按本机控制台代码页解码。
        $previousEncoding = [Console]::OutputEncoding
        try {
            [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
            $lines = & $Adb -s $Serial logcat -d -v epoch "--pid=$appPid"
            if ($LASTEXITCODE -ne 0) { throw "读取设备日志失败，详见 $run" }
        } finally {
            [Console]::OutputEncoding = $previousEncoding
        }
        $current = @($lines | Where-Object { $_ -match '^\s*(\d+)\.' -and [long]$Matches[1] -ge $startedAt })
        $current | Set-Content -Encoding utf8 -LiteralPath $processLog
        $command = $current | Select-String -Pattern ('adb am start command line override:\s*' + [regex]::Escape($ueCommandLine) + '\s*$') | Select-Object -Last 1
        $rhi = $current | Select-String -Pattern 'verbatimrhiname="(Vulkan|OpenGL)"' | Select-Object -Last 1
        $level = $current | Select-String -CaseSensitive -Pattern ('LogLoad:.*Took .* seconds to LoadMap\(' + [regex]::Escape($mapPath) + '\)') | Select-Object -Last 1
        $module = $current | Select-String -Pattern '\bLogArkSpaceVoyage:\s*Display:\s*月舰原生游戏模块已启动(?:（[^）]*）)?\s*$' | Select-Object -Last 1
        if ($command -and $rhi -and $module -and $level) {
            $actual = $rhi.Matches[0].Groups[1].Value
            if ($actual -ne $Backend) { throw "请求 $Backend，游戏实际创建了 $actual，记录在 $run" }
            @("应用 PID：$appPid", $command.Line, $rhi.Line, $module.Line, $level.Line) |
                Set-Content -Encoding utf8 -LiteralPath (Join-Path $run 'result.txt')
            Write-Host "通过：$Serial 已以 $actual 启动月舰原生模块并加载 $Map。证据保存在 $run"
            return
        }
    }
    Start-Sleep -Seconds 2
} while ((Get-Date) -lt $deadline)
throw "未在限定时间内同时取得启动参数、实际 RHI、原生模块启动、$Map 加载完成四项证据，详见 $run"
