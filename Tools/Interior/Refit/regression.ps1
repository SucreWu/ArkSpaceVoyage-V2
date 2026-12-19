# 所有回归都在全新的存档目录执行。照片重启测试只有两次启动共享同一组测试档。
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag,
    [Parameter(Mandatory)][ValidateSet('photos','hud','crew')][string]$Mode,
    [string]$Engine=$env:UE_ROOT
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$exe="$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$dir="$root\Saved\Cabin\SuspendedCity\v016_CityHome\Tests\$Tag"
if(Test-Path -LiteralPath $dir){throw '此批次已存在'}
$null=New-Item "$dir\User" -ItemType Directory
$env:ARK_PHOTO_OUT=$dir.Replace('\','/')
$opts=@("$root\ArkSpaceVoyage.uproject",'-NoSound','-NoSplash','-unattended','-nop4','-NoLiveCoding','-NoCrashDialog','-NoCrashReports','-NoAnalytics',"-UserDir=$env:ARK_PHOTO_OUT/User/",'-UTF8Output','-stdout','-FullStdOutLogOutput')
if ($Mode -eq "photos") {
    $opts=@($opts[0],'/Game/Voyage/Maps/E04_Mooring')+$opts[1..($opts.Count-1)]
    $entry="-ExecCmds=py import runpy; runpy.run_path('$($root.Replace('\','/'))/Tools/Interior/verify_photos.py')"
    foreach($pass in 'first','restart'){
        & $exe @opts -game -d3d11 -featureleveles31 -RenderOffScreen -ForceRes -ResX=1280 -ResY=720 -Seconds=540 -EnablePlugins=PythonScriptPlugin "-abslog=$env:ARK_PHOTO_OUT/$pass.log" "$entry" *> "$dir\控制台_$pass.log"
        if($LASTEXITCODE -ne 0 -or !(Test-Path "$dir\$pass.json")){throw "第 $pass 轮未取得完整相册结果 $LASTEXITCODE"}
        $result=Get-Content -LiteralPath "$dir\$pass.json" -Raw -Encoding utf8|ConvertFrom-Json
        if (!$result.passed){throw "第 $pass 轮相册回归未通过，见 $dir\$pass.json"}
        "相册 $pass 通过 $($result.checks.Count) 项，跳过 $(@($result.skipped | Where-Object {$_}).Count) 项"
    }
} else {
    & $exe @opts -NullRHI "-ExecCmds=Automation RunTests Ark.Interior.CityHome+Ark.Hud.SafeArea; Quit" "-TestExit=Automation Test Queue Empty" "-ReportExportPath=$env:ARK_PHOTO_OUT/Report" "-abslog=$env:ARK_PHOTO_OUT/run.log" *> "$dir\控制台.log"
    $rc=$LASTEXITCODE
    $f="$dir\Report\index.json"
    if($rc -ne 0 -or !(Test-Path $f)){throw "界面与路线自动化未取得报告 $rc"}
    $r=Get-Content $f -Encoding UTF8 -Raw|ConvertFrom-Json
    $cases=@($r.tests.fullTestPath)
    if ($r.succeeded -lt 2 -or $r.failed -ne 0 -or $r.notRun -gt 0 -or $cases -notcontains 'Ark.Interior.CityHome' -or $cases -notcontains 'Ark.Hud.SafeArea') {throw "舰内路线或按钮安全区回归未通过"}
    "舰内自动化 $($cases -join '，') 通过"
}
