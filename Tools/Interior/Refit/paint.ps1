param([ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag='Atlas01',[string]$Tool='D:\program\game\ArmorPaint')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Cabin\SuspendedCity\v015_Refit02\Stage01"
$art="$root\ArtSource\Blender\Interior\Hydroponics\v015_Refit02"
$bin="$work\PaintRuntime"
$history="$work\$Tag"
if (Test-Path -LiteralPath $history) {throw "已存在同名导出，请选择新批次"}
if (!(Test-Path "$bin\ArmorPaint.exe")) {Copy-Item -LiteralPath $Tool -Destination $bin -Recurse}
$null=New-Item "$history\Unreal" -ItemType Directory
foreach($file in 'base','normal','roughness','metallic','occlusion'){
    if (!(Test-Path "$art\Bake\$file.png")){throw "未生成 $file"}
}
$target="$art\Hydro.arm"
if (Test-Path $target) {Copy-Item -LiteralPath $target -Destination "$history\previous.arm"}
$code=[IO.File]::ReadAllText("$PSScriptRoot\hydro_paint.c").Replace('ROOT_HERE',$art.Replace('\','\\'))
[IO.File]::WriteAllText("$history\paint.c",$code,[Text.UTF8Encoding]::new($false))
function Invoke-HydroArtist([string]$Label,[string[]]$Params){
    $result=Start-Process -FilePath "$bin\ArmorPaint.exe" -WorkingDirectory $bin -ArgumentList $Params -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput "$history\$Label.log" -RedirectStandardError "$history\err_$Label.log"
    Get-Content "$history\$Label.log" -Encoding utf8 -Tail 8
    Get-Content "$history\err_$Label.log" -Encoding utf8 -Tail 4
    if ($result.ExitCode -ne 0) {throw "材质流程中断 $Label $($result.ExitCode)"}
}
Invoke-HydroArtist 'Paint' @('--background',"""$art\HydroPlate.obj""",'--script',"""$history\paint.c""")
if (!(Test-Path $target) -or ((Get-Item $target).LastWriteTime -lt (Get-Item "$history\paint.c").LastWriteTime) -or (Select-String "$history\Paint.log" -Pattern '缺少材质通道')) {throw "材质工程未生成"}
Invoke-HydroArtist 'Reopen' @('--background',"""$target""",'--export-textures','png','unreal',"""$history\Unreal""")
if ((Get-ChildItem "$history\Unreal" -Filter '*.png').Count -ne 3) {throw "需同时导出底色、法线与 ORM"}
Get-ChildItem "$history\Unreal" |Select-Object Name,Length
