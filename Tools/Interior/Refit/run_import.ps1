param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag,
    [ValidatePattern('^[a-zA-Z0-9_]+\.py$')][string]$Script="import_hydro.py",
    [string]$Engine=$env:UE_ROOT)
$ErrorActionPreference='Stop'
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$env:ARK_REFIT_ROOT=$root
$env:ARK_REFIT_ART="$root\ArtSource\Blender\Interior\Hydroponics\v015_Refit02"
$env:ARK_REFIT_STAGE="$root\Saved\Cabin\SuspendedCity\v015_Refit02\Stage01"
$dir="$env:ARK_REFIT_STAGE\$Tag"
$env:ARK_REFIT_IMPORT=$dir
if (Test-Path $dir) {throw "已存在导入批次"}
$null=New-Item "$dir\User" -ItemType Directory
$exe="$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
& $exe "$root\ArkSpaceVoyage.uproject" -run=pythonscript "-script=$($PSScriptRoot.Replace('\','/'))/$Script" -EnablePlugins=PythonScriptPlugin -NullRHI -unattended -nop4 -NoSound -NoSplash -NoLiveCoding -NoAssetRegistryCache -NoAnalytics -NoCrashDialog "-UserDir=$dir\User/" "-abslog=$dir\run.log" "-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.FBX=0" "-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.Texture=0" -UTF8Output -stdout -FullStdOutLogOutput *> "$dir\控制台.log"
$rc=$LASTEXITCODE
Get-Content "$dir\控制台.log" -Encoding utf8|Where-Object {$_ -match 'LogPython:|Error:|Warning: Failed to import' }|Select-Object -Last 11|ForEach-Object {$_.Substring(0,[math]::Min(242,$_.Length))}
if($rc -ne 0 -or !(Test-Path "$dir\完成.json")) {throw "样板导入批次 $Tag 未通过 $rc"}
