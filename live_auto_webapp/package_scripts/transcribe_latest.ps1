$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$ffmpeg = Join-Path $root "tools\ffmpeg\ffmpeg.exe"
if (-not (Test-Path -LiteralPath $ffmpeg)) { throw "Bundled FFmpeg not found: $ffmpeg" }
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
$sessionVideos = $videos |
  Where-Object {
    $thisExtPattern = [regex]::Escape($_.Extension)
    [regex]::Replace($_.FullName, "_\d{3}$thisExtPattern$", $_.Extension) -eq $sessionKey
  } |
  Sort-Object FullName

$video = $latest
if ($sessionVideos.Count -gt 1) {
  $mergedDir = Join-Path $root "merged"
  New-Item -ItemType Directory -Force -Path $mergedDir | Out-Null

  $sessionName = [IO.Path]::GetFileNameWithoutExtension($sessionKey)
  $mergedVideo = Join-Path $mergedDir ($sessionName + "_full" + $latest.Extension)
  $concatList = Join-Path $mergedDir ($sessionName + "_concat.txt")

  $listLines = $sessionVideos | ForEach-Object {
    "file '$($_.FullName.Replace("'", "'\''"))'"
  }
  [IO.File]::WriteAllLines($concatList, [string[]]$listLines, [Text.UTF8Encoding]::new($false))

  Write-Host "Detected segmented recording:"
  $sessionVideos | ForEach-Object { Write-Host "  $($_.FullName)" }
  Write-Host "Merging to: $mergedVideo"
  & $ffmpeg -y -f concat -safe 0 -i $concatList -c copy $mergedVideo
  if ($LASTEXITCODE -ne 0) { throw "ffmpeg merge failed with exit code $LASTEXITCODE" }

  $video = Get-Item -LiteralPath $mergedVideo
}

Set-Content -Path (Join-Path $root "latest_video.txt") -Value $video.FullName -Encoding UTF8

$funclip = Join-Path $root "FunClip"
$python = Join-Path $funclip ".venv\Scripts\python.exe"
$outdir = Join-Path $root "transcripts"
$log = Join-Path $outdir "latest_transcript.txt"
New-Item -ItemType Directory -Force -Path $outdir | Out-Null
Write-Host "Transcribing: $($video.FullName)"

if (-not (Test-Path $python)) {
  throw "FunClip python not found: $python"
}

$statusText = "Transcription is running. Please wait until the task finishes.`nVideo: $($video.FullName)`nStarted: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`n"
Set-Content -Path (Join-Path $outdir "latest_text.txt") -Value $statusText -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_timed_text.txt") -Value $statusText -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_timed_text.md") -Value ("# Transcription Running`n`n" + $statusText) -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest.srt") -Value "" -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_segments.csv") -Value "index,start,end,text`n" -Encoding UTF8

$oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $python (Join-Path $funclip "cli_recog.py") $video.FullName $outdir *> $log
$code = $LASTEXITCODE
$ErrorActionPreference = $oldPreference

Get-Content -Path $log -Tail 80 -Encoding UTF8
if ($code -ne 0) {
  $failText = "Transcription failed. No transcript was generated.`nVideo: $($video.FullName)`nFailed: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`nLog: $log`n`nPlease check the tail of latest_transcript.txt."
  Set-Content -Path (Join-Path $outdir "latest_text.txt") -Value $failText -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_timed_text.txt") -Value $failText -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_timed_text.md") -Value ("# Transcription Failed`n`n" + $failText) -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest.srt") -Value "" -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_segments.csv") -Value "index,start,end,text`n" -Encoding UTF8
  throw "Transcription failed with exit code $code. See $log"
}
Write-Host "Transcript log: $log"
Write-Host "Clean text: $(Join-Path $outdir 'latest_text.txt')"
Write-Host "SRT: $(Join-Path $outdir 'latest.srt')"
Write-Host "Timed text: $(Join-Path $outdir 'latest_timed_text.md')"
Write-Host "Segments CSV: $(Join-Path $outdir 'latest_segments.csv')"


