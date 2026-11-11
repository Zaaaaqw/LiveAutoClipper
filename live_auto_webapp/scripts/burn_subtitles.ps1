param(
  [Parameter(Mandatory = $true)][string]$Video,
  [Parameter(Mandatory = $true)][string]$Subtitle,
  [ValidateRange(16, 64)][int]$FontSize = 26,
  [ValidateSet("bottom", "top")][string]$Position = "bottom",
  [ValidateSet("white", "yellow")][string]$Color = "white"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$ffmpeg = Join-Path $root "tools\ffmpeg\ffmpeg.exe"
$outputDir = Join-Path $root "subtitled"
$workRoot = Join-Path $root "runtime\subtitle_work"
$workDir = Join-Path $workRoot ([guid]::NewGuid().ToString("N"))
$pushed = $false

if (-not (Test-Path -LiteralPath $ffmpeg -PathType Leaf)) {
  throw "FFmpeg not found: $ffmpeg"
}
if (-not (Test-Path -LiteralPath $Video -PathType Leaf)) {
  throw "Video not found: $Video"
}
if (-not (Test-Path -LiteralPath $Subtitle -PathType Leaf)) {
  throw "Subtitle not found: $Subtitle"
}

New-Item -ItemType Directory -Force -Path $outputDir, $workDir | Out-Null
$localSubtitle = Join-Path $workDir "subtitle.srt"
Copy-Item -LiteralPath $Subtitle -Destination $localSubtitle -Force

$alignment = if ($Position -eq "top") { 8 } else { 2 }
$marginV = 48
$primaryColour = if ($Color -eq "yellow") { "&H0000FFFF" } else { "&H00FFFFFF" }
$style = "FontName=Microsoft YaHei,FontSize=$FontSize,PrimaryColour=$primaryColour,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=0,Alignment=$alignment,MarginV=$marginV"
$filter = "subtitles=filename='subtitle.srt':charenc=UTF-8:force_style='$style'"
$outputName = "{0}_subtitled_{1}.mp4" -f ([IO.Path]::GetFileNameWithoutExtension($Video)), (Get-Date -Format "yyyyMMdd_HHmmss")
$outputPath = Join-Path $outputDir $outputName

try {
  Push-Location $workDir
  $pushed = $true
  Write-Output "PROGRESS:20:Preparing subtitles"
  $arguments = @(
    "-hide_banner", "-y",
    "-i", $Video,
    "-vf", $filter,
    "-map", "0:v:0",
    "-map", "0:a?",
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-crf", "20",
    "-c:a", "aac",
    "-b:a", "160k",
    "-movflags", "+faststart",
    $outputPath
  )
  & $ffmpeg @arguments
  $exitCode = $LASTEXITCODE
  if ($exitCode -ne 0) {
    throw "FFmpeg subtitle rendering failed with exit code $exitCode"
  }
  if (-not (Test-Path -LiteralPath $outputPath -PathType Leaf) -or (Get-Item -LiteralPath $outputPath).Length -le 0) {
    throw "Subtitle video was not created."
  }
  Write-Output "PROGRESS:100:Subtitle video completed"
  Write-Output $outputPath
}
finally {
  if ($pushed) { Pop-Location }
  if (Test-Path -LiteralPath $workDir) {
    Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue
  }
}
