param(
  [Parameter(Mandatory=$true)][string]$Start,
  [Parameter(Mandatory=$true)][string]$End
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$ffmpeg = Join-Path $root "tools\ffmpeg\ffmpeg.exe"
if (-not (Test-Path -LiteralPath $ffmpeg)) { throw "Bundled FFmpeg not found: $ffmpeg" }
$video = Get-Content -Path (Join-Path $root "latest_video.txt") -Raw -Encoding UTF8
$video = $video.Trim()
if (-not (Test-Path $video)) { throw "Latest video not found: $video" }
$clipsDir = Join-Path $root "clips"
New-Item -ItemType Directory -Force -Path $clipsDir | Out-Null
$out = Join-Path $clipsDir ("clip_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".mp4")
& $ffmpeg -y -ss $Start -to $End -i $video -c copy $out
if ($LASTEXITCODE -ne 0) { throw "ffmpeg cut failed with exit code $LASTEXITCODE" }
Write-Host $out


