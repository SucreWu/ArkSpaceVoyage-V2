# 在全新独立副本内有意漏拷一个样板资产。原工程保留完整，故障样本不参加正式回归计数或出包。
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]{1,20}$')][string]$Tag,
    [Parameter(Mandatory)][ValidateSet('SM_HydroHeart','M_D08Horizon')][string]$Omit,
    [string]$Engine=$env:UE_ROOT,
    [string]$Python='D:\program\anaconda3\python.exe'
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="D:\UE5-Projects\v015_Refit02\Failure_$Tag"
$dir="$root\Saved\Cabin\SuspendedCity\v015_Refit02\Stage01\Fallback\$Tag"
if ((Test-Path -LiteralPath $work) -or (Test-Path -LiteralPath $dir)) {throw '现有故障排查数据保留，换新标签执行'}
$manifest=Get-Content -LiteralPath "$env:ARK_REFIT_DROP\构建.json" -Encoding utf8 -Raw|ConvertFrom-Json
$binary='UnrealEditor-ArkSpaceVoyage.dll'
$relative="Content\Voyage\Interior\Hydroponics"
$missing="$relative\$Omit.uasset"
$real=(Get-FileHash -LiteralPath "$root\$missing" -Algorithm SHA256).Hash
$editor=(Get-FileHash -LiteralPath "$root\Binaries\Win64\$binary" -Algorithm SHA256).Hash
if ($editor -ne $manifest.编辑器 -or (Get-ChildItem -LiteralPath "$root\$relative" -File -Filter '*.uasset').Count -ne 10){
    throw '测试前编辑器或样板资产清单与本轮构建不一致'
}
$null=New-Item -ItemType Directory -Path "$work\Binaries\Win64","$work\Tools\Interior\Refit",$dir
Copy-Item -LiteralPath "$root\ArkSpaceVoyage.uproject" -Destination $work
foreach($name in 'Source','Config'){
    Copy-Item -LiteralPath "$root\$name" -Destination $work -Recurse
}
foreach($name in 'ArkSpaceVoyageEditor.target',$binary,'UnrealEditor.modules'){
    Copy-Item -LiteralPath "$root\Binaries\Win64\$name" -Destination "$work\Binaries\Win64"
}
foreach($name in 'preview.ps1','verify_ports.py'){
    Copy-Item -LiteralPath "$PSScriptRoot\$name" -Destination "$work\Tools\Interior\Refit"
}
# 只从源目录读取。新目录的资产清单恰好少此一件，并且没有用户目录或手机存档。
$sourceFiles=Get-ChildItem -LiteralPath "$root\Content" -Recurse -File
$dirs=@{}
foreach($item in $sourceFiles){
    if ($item.LinkType) {throw '不复制带外部链接的资产'}
    $relativeFile=[IO.Path]::GetRelativePath($root,$item.FullName)
    if($relativeFile -eq $missing){continue}
    if(!$relativeFile.StartsWith('Content\') -or $relativeFile.Contains('..')){throw '请复核内容文件的实际路径'}
    $dest=[IO.Path]::Combine($work,$relativeFile)
    $folder=[IO.Path]::GetDirectoryName($dest)
    if(!$dirs.ContainsKey($folder)){
        $null=[IO.Directory]::CreateDirectory($folder)
        $dirs[$folder]=$true
    }
    [IO.File]::Copy($item.FullName,$dest,$false)
}
if ((Test-Path "$work\$missing") -or (Get-ChildItem -LiteralPath "$work\Content" -Recurse -File).Count -ne $sourceFiles.Count-1) {
    throw '隔离样本的缺件不符合计划'
}
& "$work\Tools\Interior\Refit\preview.ps1" -Tag $Tag -Mode ports -Fps 24 -Stage Stage01 -Engine $Engine
$captured="$work\Saved\Cabin\SuspendedCity\v015_Refit02\Stage01\$Tag"
if ((Get-FileHash -LiteralPath "$root\$missing" -Algorithm SHA256).Hash -ne $real) {throw '原工程资产已变化'}
$original="$root\Saved\Cabin\SuspendedCity\v015_Refit02\Stage00\Ports7B"
& $Python "$PSScriptRoot\check_missing.py" $captured $original $dir $Omit $real $editor
if ($LASTEXITCODE -ne 0) {throw '请检查独立副本的故障回退'}
