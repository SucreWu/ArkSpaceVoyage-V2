param(
    [Parameter(Mandatory = $true)]
    [string]$EngineRoot,
    [ValidateSet('E04_Mooring', 'E06_Ridge', 'K09_IceField')]
    [string[]]$Maps = @('E04_Mooring', 'E06_Ridge', 'K09_IceField')
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$project = Join-Path $projectRoot 'ArkSpaceVoyage.uproject'
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$run = Join-Path $projectRoot ('Saved/M0Checks/Play-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$previousLevel = $env:ARK_M0_LEVEL
$previousReport = $env:ARK_M0_REPORT
$entry = "-ExecCmds=py import runpy; runpy.run_path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'Tools/M0/verify_play.py')"
try {
    $failedMaps = @()
    foreach ($level in $Maps) {
        $env:ARK_M0_LEVEL = $level
        $env:ARK_M0_REPORT = Join-Path $run "$level.json"
        $argsForMap = @()
        if ($level -ne 'E04_Mooring') {
            $argsForMap = @("/Game/Voyage/Maps/$level")
        }
        & $editor $project @argsForMap -game -NullRHI -RenderOffScreen -ForceRes -ResX=960 -ResY=540 -NoSound -NoSplash -unattended -NoLiveCoding -Seconds=3 -EnablePlugins=PythonScriptPlugin $entry "-abslog=$run/$level.log" *> $null
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $env:ARK_M0_REPORT)) {
            $failedMaps += $level
            Write-Warning "关卡启动或查询失败，详见 $run/$level.log"
            continue
        }
        $result = Get-Content -LiteralPath $env:ARK_M0_REPORT -Raw -Encoding utf8 | ConvertFrom-Json
        if (-not $result.passed) {
            $failedMaps += $level
            $failedChecks = $result.checks.PSObject.Properties | Where-Object { -not $_.Value } | ForEach-Object Name
            Write-Warning "关卡 $level 未通过 $($failedChecks -join '、')，详见 $env:ARK_M0_REPORT"
            continue
        }
        Write-Host "通过 $level"
    }
    Write-Host "核验记录 $run"
    if ($failedMaps.Count -gt 0) {
        throw "未通过核验的关卡：$($failedMaps -join '、')"
    }
} finally {
    $env:ARK_M0_LEVEL = $previousLevel
    $env:ARK_M0_REPORT = $previousReport
}
