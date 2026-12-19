# 重开检查只读美术源文件。试生成全部写到新目录，避免覆盖手工修改和已经导入的 FBX。
[CmdletBinding()]
param(
    [ValidateSet('Verify','Generate')][string]$Mode='Verify',
    [string]$Destination,
    [string]$Blender='D:\Blender\blender.exe',
    [string]$Python='D:\program\anaconda3\python.exe'
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..").Path
$base = "$repo\ArtSource\Blender\Interior\v019_Tide"
$hydro = "$repo\ArtSource\Blender\Interior\Hydroponics\v015_Refit02"
$names = 'ROOM_SRC','ROOM_KIT','ROOM_ART','ROOM_SAVE','ROOM_WORK','ARK_REFIT_ART','PYTHONUTF8','PYTHONDONTWRITEBYTECODE','TEMP','TMP'
$old = @{}
foreach ($name in $names) { $old[$name] = [Environment]::GetEnvironmentVariable($name) }
function Invoke-CabinBlender([string]$Entry) {
    & $Blender -b -t 6 --factory-startup --disable-autoexec --python-exit-code 1 -P "$PSScriptRoot\$Entry.py" *> "$env:ROOM_SAVE\$Entry.log"
    $rc = $LASTEXITCODE
    Get-Content -LiteralPath "$env:ROOM_SAVE\$Entry.log" -Encoding utf8 -Tail 7
    if ($rc -ne 0) { throw "Blender 检查未通过，请查阅 $Entry.log" }
}
try {
    $env:ROOM_SRC = $repo
    $env:ROOM_KIT = $PSScriptRoot
    $env:ROOM_ART = $base
    $env:ARK_REFIT_ART = $hydro
    $env:PYTHONUTF8 = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    if ($Mode -eq 'Generate') {
        if (!$Destination -or ![IO.Path]::IsPathFullyQualified($Destination)) { throw '请为试生成指定新的绝对目录' }
        $stage = [IO.Path]::GetFullPath($Destination)
        if (Test-Path -LiteralPath $stage) { throw "为保留已有文件，请使用全新输出目录 $stage" }
        $null = New-Item -ItemType Directory -Path $stage
        $env:ROOM_SRC = $stage
        $env:ROOM_ART = "$stage\ArtSource\Blender\Interior\v019_Tide"
        $env:ROOM_SAVE = "$stage\Check"
        $null = New-Item -ItemType Directory -Path "$stage\Source\ArkSpaceVoyage\Private",$env:ROOM_ART
        foreach ($leaf in 'Coating','PlanterPaint','T_OrbitalDawn.png','T_SuspendedSea.png','色板.json') {
            Copy-Item -LiteralPath "$base\$leaf" -Destination $env:ROOM_ART -Recurse
        }
    } else {
        $env:ROOM_SAVE = "$repo\Saved\Hud\v019_Hud\Source$(Get-Date -Format 'yyyyMMdd_HHmmss_fff')"
    }
    $null = New-Item -ItemType Directory -Path $env:ROOM_SAVE
    $env:ROOM_WORK = $env:ROOM_SAVE
    $env:TEMP = $env:ROOM_SAVE
    $env:TMP = $env:ROOM_SAVE
    if ($Mode -eq 'Generate') {
        Invoke-CabinBlender 'rig_check'
        & $Python -X utf8 -c "import sys,os;sys.path.insert(0,os.environ['ROOM_KIT']);import finish;finish.screens()"
        if ($LASTEXITCODE -ne 0) {throw '检修台投影导出失败'}
        Invoke-CabinBlender 'build_rooms'
        & $Python -X utf8 "$PSScriptRoot\layout.py"
        if ($LASTEXITCODE -ne 0) {throw '装配表导出失败'}
    }
    Invoke-CabinBlender 'verify_blend'
    $report = Get-Content -LiteralPath "$env:ROOM_SAVE\重开装配.json" -Raw -Encoding utf8 | ConvertFrom-Json
    if (!$report.通过) { throw '源文件复读检查失败' }
    "已核对六个场景与内嵌图像，记录位于 $env:ROOM_SAVE"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $old[$name]) }
}
