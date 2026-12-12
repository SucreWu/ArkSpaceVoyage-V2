# 在独立源码目录也可以编译编辑器模块，无需先导入游戏资源。
param(
    [string]$EngineRoot = $env:UE_ROOT
)

$ErrorActionPreference = 'Stop'
$project = Join-Path (Split-Path -Parent $PSScriptRoot) 'ArkSpaceVoyage.uproject'
if (-not $EngineRoot) {
    $version = (Get-Content -LiteralPath $project -Raw -Encoding UTF8 | ConvertFrom-Json).EngineAssociation
    $key = "HKLM:\SOFTWARE\EpicGames\Unreal Engine\$version"
    $EngineRoot = (Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue).InstalledDirectory
}
if (-not $EngineRoot) {
    throw '未找到 Unreal Engine，请设置 UE_ROOT 或传入 -EngineRoot。'
}
$build = Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat'
if (-not (Test-Path -LiteralPath $build -PathType Leaf)) {
    throw "请指定包含 Engine 目录的 UE 安装根目录，未找到 $build"
}
& (Resolve-Path -LiteralPath $build).Path ArkSpaceVoyageEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE -utf8output
if ($LASTEXITCODE -ne 0) {
    throw "编辑器模块编译失败，退出码 $LASTEXITCODE"
}
