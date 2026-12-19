param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag,
    [ValidateSet('ports','orbit','garden','motion','mixed')][string]$Mode='ports',
    [ValidateRange(12,60)][int]$Fps=24,
    [string]$Stage='Tests',
    [string]$Engine=$env:UE_ROOT,
    [ValidateRange(960,2560)][int]$Width=1280,
    [switch]$WithCell
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
$editor=Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $editor) -or $Stage -notmatch '^(Tests|Stage0[0-4])$') { throw "请检查阶段名和 UE 5.8 目录" }
$dir="$root\Saved\Cabin\SuspendedCity\v016_CityHome\$Stage\$Tag"
if(Test-Path -LiteralPath $dir){ throw "已有走查记录，换一个新批次名 $dir" }
$null=New-Item -ItemType Directory -Path "$dir\User"
$env:ARK_CABIN_EXTRA='1'
$env:ARK_REFIT_MODE=$Mode
$env:ARK_REFIT_FPS="$Fps"
$env:ARK_REFIT_CELL= [int]$WithCell.IsPresent
$env:ARK_REFIT_OUT=$dir.Replace('\','/')
$env:ARK_CABIN_OUT=$env:ARK_REFIT_OUT
$script='Refit/verify_ports.py'
$report='取证.json'
if ($Mode -eq 'orbit') { $script='verify_interior.py'; $report='result.json' }
$entry="-ExecCmds=py import runpy; runpy.run_path('$($root.Replace('\','/'))/Tools/Interior/$script')"
& $editor "$root\ArkSpaceVoyage.uproject" /Game/Voyage/Maps/E04_Mooring -game -d3d11 -RenderOffScreen -ForceRes "-ResX=$Width" -ResY=720 -NoSound -NoSplash -unattended -NoLiveCoding -NoP4 -NoAnalytics -NoCrashDialog -Seconds=700 -EnablePlugins=PythonScriptPlugin -featureleveles31 -UseFixedTimeStep "-FPS=$Fps" "-UserDir=$env:ARK_REFIT_OUT/User/" "-abslog=$env:ARK_REFIT_OUT/run.log" -ArkRouteStats -ArkHydroStats -UTF8Output -stdout -FullStdOutLogOutput "$entry" *> "$dir\控制台.log"
$rc=$LASTEXITCODE
if ($rc -ne 0 -or !(Test-Path "$dir\$report")) {
    Get-Content "$dir\控制台.log" -Encoding UTF8 -Tail 12
    throw "未取得完整走查结果，退出码 $rc"
}
$j=Get-Content "$dir\$report" -Encoding UTF8 -Raw|ConvertFrom-Json
"走查 $Tag ，原图 $((Get-ChildItem -LiteralPath $dir -Filter *.png).Count) 张，结果 $dir\$report"
if (!($j.passed -or $j.通过)) { throw "走查失败 $($j.错误) $($j.error)" }
