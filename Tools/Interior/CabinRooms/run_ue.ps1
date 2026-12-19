param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag,
    [ValidatePattern('^[a-zA-Z0-9_]+\.py$')][string]$Script="check_rooms.py",
    [string]$Engine=$env:UE_ROOT,
    [ValidateRange(960,4096)][int]$Width=1440,
    [ValidateRange(540,1440)][int]$Height=810,
    [int]$Fps=24,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string]$ResumeHud,
    [switch]$Import
)
$ErrorActionPreference='Stop'
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$env:ROOM_SRC=$root
$env:ROOM_KIT=$PSScriptRoot
$env:ROOM_ART="$root\ArtSource\Blender\Interior\v019_Tide"
$env:ROOM_SAVE="$root\Saved\Hud\v019_Hud"
$env:ARK_REFIT_ROOT=$root
$env:ARK_REFIT_FPS=$Fps
$env:ARK_CABIN_EXTRA='1'
$env:ARK_REFIT_OUT="$env:ROOM_SAVE\$Tag"
$dir=$env:ARK_REFIT_OUT
if (Test-Path -LiteralPath $dir) {throw "该批次已存在 $dir"}
$null=New-Item -ItemType Directory -Path "$dir\User"
$editor="$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$project="$root\ArkSpaceVoyage.uproject"
$file="$($PSScriptRoot.Replace('\','/'))/$Script"
if ($Script -eq "check_route.py") {
    $file = "$($PSScriptRoot.Replace('\','/'))/../CityCrew/check_route.py"
}
$userDir = "$dir\User"
if ($Script -eq 'check_hud.py') {
    $env:HUD_WIDTH=$Width
    $env:HUD_HEIGHT=$Height
    $env:HUD_RESUME=[int][bool]$ResumeHud
    if ($ResumeHud) {
        $userDir = "$env:ROOM_SAVE\$ResumeHud\User"
        if (!(Test-Path -LiteralPath "$userDir\Saved\Config\WindowsEditor\GameUserSettings.ini")) {throw "缺少上个批次的游戏设置"}
    }
}
$opts=@("-EnablePlugins=PythonScriptPlugin","-NoSound","-NoSplash","-unattended","-NoLiveCoding","-nop4","-NoAnalytics","-NoCrashDialog","-UserDir=$userDir/","-abslog=$dir\run.log","-UTF8Output","-stdout","-FullStdOutLogOutput")
if($Script -eq "check_hud.py"){ $opts+="-ArkHudTest" }
if($Script -eq "proof.py"){ $opts+="-ArkCabinLab" }
if($Import) {
    & $editor "$project" -run=pythonscript "-script=$file" -NullRHI -NoAssetRegistryCache "-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.FBX=0" "-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.Texture=0" @opts *> "$dir\控制台.log"
} else {
    & $editor "$project" /Game/Voyage/Maps/E04_Mooring -game -d3d11 -RenderOffScreen -ForceRes "-ResX=$Width" "-ResY=$Height" -Seconds=700 -featureleveles31 -UseFixedTimeStep "-FPS=$Fps" -ArkRouteStats -ArkHydroStats @opts "-ExecCmds=py import runpy; runpy.run_path('$file')" *> "$dir\控制台.log"
}
$rc=$LASTEXITCODE
Get-Content -LiteralPath "$dir\控制台.log" -Encoding utf8|Where-Object {$_ -match 'LogPython:|Error:|Warning: Failed to import|Failed to compile Material' }|Select-Object -Last 13|ForEach-Object {$_.Substring(0,[math]::Min(242,$_.Length))}
if ($rc -ne 0 -or !(Test-Path -LiteralPath "$dir\完成.json")) {throw "未通过 $Tag ，退出码 $rc"}
$j=Get-Content -LiteralPath "$dir\完成.json" -Encoding utf8 -Raw|ConvertFrom-Json
if (!$j.通过) {throw "未通过 $Tag ，$($j.错误)"}
"通过 $Tag ，见 $dir\完成.json"
