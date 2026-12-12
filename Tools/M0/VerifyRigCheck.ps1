param(
    [Parameter(Mandatory = $true)]
    [string]$EngineRoot
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$project = Join-Path $projectRoot 'ArkSpaceVoyage.uproject'
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$run = Join-Path $projectRoot ('Saved/M0Checks/RigPlay-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run -Force | Out-Null
$previous = $env:ARK_RIG_CHECK_DIR
$entry = "-ExecCmds=py import runpy; runpy.run_path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'Tools/M0/verify_rig_play.py')"
try {
    $env:ARK_RIG_CHECK_DIR = $run
    $log = Join-Path $run 'RigCheckGame.log'
    & $editor $project '/Game/Voyage/Maps/M0_RigCheck' -game -d3d11 -RenderOffscreen -NoSound -NoSplash -unattended -NoLiveCoding -Seconds=30 -ResX=960 -ResY=540 -ForceRes -EnablePlugins=PythonScriptPlugin $entry "-abslog=$log" *> $null
    $report = Join-Path $run 'RigCheckPlay.json'
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $report)) {
        throw "游戏进程未完成采样，详见 $log"
    }
    $result = Get-Content -LiteralPath $report -Encoding UTF8 -Raw | ConvertFrom-Json
    if (-not $result.passed -or (Select-String -Path $log -Pattern 'missing usage flag' -Quiet)) {
        throw "活动件、镜头、LOD 或材质未通过，详见 $run"
    }
    Write-Host "通过六个组件和两个完整周期，运行记录 $run"
} finally {
    $env:ARK_RIG_CHECK_DIR = $previous
}
