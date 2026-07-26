$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$patterns = @("*.mp4", "*.ts", "*.flv", "*.mkv")

$stopScript = Join-Path $root "scripts\stop_record.ps1"
if (Test-Path $stopScript) {
  Write-Host "Stopping recorder before transcription..."
  & powershell -ExecutionPolicy Bypass -File $stopScript
  Start-Sleep -Seconds 3
}

$sessionFile = Join-Path $root "recording_session_start.txt"
$sessionStart = $null
if (Test-Path $sessionFile) {
  $sessionStartText = (Get-Content -Path $sessionFile -Raw).Trim()
  if ($sessionStartText) {
    $sessionStart = [datetime]::Parse($sessionStartText)
  }
}

$videos = @()
for ($i = 0; $i -lt 18; $i++) {
  $videos = foreach ($p in $patterns) {
    Get-ChildItem -Path (Join-Path $root "records") -Recurse -File -Filter $p -ErrorAction SilentlyContinue |
      Where-Object { $_.Length -gt 1024 }
  }
  if ($sessionStart) {
    $videos = $videos | Where-Object {
      $_.CreationTime -ge $sessionStart.AddSeconds(-5) -or
      $_.LastWriteTime -ge $sessionStart.AddSeconds(-5)
    }
  }
  if ($videos) { break }
  Write-Host "Waiting for new recording file to be written... $($i + 1)/18"
  Start-Sleep -Seconds 5
}

if (-not $videos) {
  throw "No new non-empty video found for this recording session after waiting. Check $(Join-Path $root 'logs\recorder.out.log') to see whether the live room was offline or fetch failed."
}

$latest = $videos | Sort-Object CreationTime,LastWriteTime -Descending | Select-Object -First 1
$extPattern = [regex]::Escape($latest.Extension)
$sessionKey = [regex]::Replace($latest.FullName, "_\d{3}$extPattern$", $latest.Extension)
$sessionName = [IO.Path]::GetFileNameWithoutExtension($sessionKey)

$sessionVideos = $videos |
  Where-Object {
    $thisExtPattern = [regex]::Escape($_.Extension)
    [regex]::Replace($_.FullName, "_\d{3}$thisExtPattern$", $_.Extension) -eq $sessionKey
  } |
  Sort-Object FullName

$funclip = Join-Path $root "FunClip"
$python = Join-Path $funclip ".venv\Scripts\python.exe"
$outRoot = Join-Path (Join-Path $root "transcripts") $sessionName
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

if (-not (Test-Path $python)) {
  throw "FunClip python not found: $python"
}

Set-Content -Path (Join-Path $root "latest_video.txt") -Value $latest.FullName -Encoding UTF8

Write-Host "Detected $($sessionVideos.Count) segment(s):"
$sessionVideos | ForEach-Object { Write-Host "  $($_.FullName)" }
Write-Host ""

$index = 0
foreach ($video in $sessionVideos) {
  $partName = [IO.Path]::GetFileNameWithoutExtension($video.Name)
  $outdir = Join-Path $outRoot $partName
  $log = Join-Path $outdir "transcript.log"
  New-Item -ItemType Directory -Force -Path $outdir | Out-Null

  Write-Host "Transcribing part $index`: $($video.FullName)"
  $oldPreference = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  & $python (Join-Path $funclip "cli_recog.py") $video.FullName $outdir *> $log
  $code = $LASTEXITCODE
  $ErrorActionPreference = $oldPreference

  if ($code -ne 0) {
    throw "Part $index transcription failed with exit code $code. See $log"
  }

  Write-Host "Done part $index -> $outdir"
  $index += 1
}

Write-Host ""
Write-Host "All parts done."
Write-Host "Output root: $outRoot"
Write-Host "Note: each part transcript starts from 00:00:00. Add 30 minutes per previous part when cutting from the full recording."


