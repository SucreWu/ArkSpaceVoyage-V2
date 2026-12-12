param(
    [Parameter(Mandatory = $true)][string]$EngineRoot,
    [Parameter(Mandatory = $true)][string]$AndroidSdk,
    [Parameter(Mandatory = $true)][string]$AndroidNdk,
    [Parameter(Mandatory = $true)][string]$JavaHome,
    [string]$ArchiveDir
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$project = Join-Path $projectRoot 'ArkSpaceVoyage.uproject'
if (-not $ArchiveDir) {
    $ArchiveDir = 'Saved/Packages/M0'
}
if (-not [System.IO.Path]::IsPathRooted($ArchiveDir)) {
    $ArchiveDir = Join-Path $projectRoot $ArchiveDir
}
$ArchiveDir = [System.IO.Path]::GetFullPath($ArchiveDir)

# 源码仓库可以单独编译模块，生成游戏安装包前还要补齐配置中列出的关卡。
$gameConfig = Join-Path $projectRoot 'Config/DefaultGame.ini'
$maps = @(foreach ($line in Get-Content -LiteralPath $gameConfig -Encoding UTF8) {
    if ($line -match '^\s*\+?MapsToCook\s*=') {
        if ($line -notmatch 'FilePath\s*=\s*"/Game/([^"]+)"') {
            throw "无法从 Config/DefaultGame.ini 解析关卡路径：$line"
        }
        "Content/$($Matches[1]).umap"
    }
})
if ($maps.Count -eq 0) {
    throw 'Config/DefaultGame.ini 未指定要打包的关卡，请检查 MapsToCook。'
}
$missing = @($maps | Where-Object { -not (Test-Path -LiteralPath (Join-Path $projectRoot $_) -PathType Leaf) })
if ($missing.Count -gt 0) {
    throw "无法生成安卓安装包。请先将完整游戏资源放入工程的 Content 目录。缺少关卡：$($missing -join '、')"
}

$EngineRoot = (Resolve-Path -LiteralPath $EngineRoot).Path
$uat = Join-Path $EngineRoot 'Engine/Build/BatchFiles/RunUAT.bat'
$sdk = (Resolve-Path -LiteralPath $AndroidSdk).Path
$ndk = (Resolve-Path -LiteralPath $AndroidNdk).Path
$jdk = (Resolve-Path -LiteralPath $JavaHome).Path
$previous = @{}
$values = @{
    ANDROID_HOME = $sdk
    ANDROID_SDK_ROOT = $sdk
    NDKROOT = $ndk
    NDK_ROOT = $ndk
    JAVA_HOME = $jdk
    Path = "$(Join-Path $jdk 'bin');$(Join-Path $sdk 'platform-tools');$env:Path"
}
try {
    foreach ($name in $values.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $values[$name], 'Process')
    }
    & $uat BuildCookRun "-project=$project" -platform=Android -cookflavor=ASTC -clientconfig=Development -build -cook -stage -pak -package -archive "-archivedirectory=$ArchiveDir" -unattended -nop4 -utf8output
    if ($LASTEXITCODE -ne 0) {
        throw "Android 构建失败，UAT 退出码 $LASTEXITCODE"
    }
    $packages = @(Get-ChildItem -LiteralPath $ArchiveDir -Recurse -Filter '*.apk' -File)
    if ($packages.Count -eq 0) {
        throw "构建结束但归档目录中没有 APK：$ArchiveDir"
    }
    $python = Join-Path $EngineRoot 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
    foreach ($package in $packages) {
        & $python -X utf8 (Join-Path $PSScriptRoot 'verify_android_package.py') $package.FullName --engine $EngineRoot
        if ($LASTEXITCODE -ne 0) {
            throw "APK 内容复验失败：$($package.FullName)"
        }
    }
    $packages | Select-Object FullName, Length
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
