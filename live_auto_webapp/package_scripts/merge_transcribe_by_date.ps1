param(
  [Parameter(Mandatory=$true)][string]$Date,
  [string]$Keyword = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$ffmpeg = Join-Path $root "tools\ffmpeg\ffmpeg.exe"
if (-not (Test-Path -LiteralPath $ffmpeg)) { throw "Bundled FFmpeg not found: $ffmpeg" }
$records = Join-Path $root "records"
$mergedDir = Join-Path $root "merged"
$outdir = Join-Path $root "transcripts"
$funclip = Join-Path $root "FunClip"
$python = Join-Path $funclip ".venv\Scripts\python.exe"

New-Item -ItemType Directory -Force -Path $mergedDir,$outdir | Out-Null

if (-not (Test-Path $python)) {
  throw "FunClip python not found: $python"
}

$patterns = @("*.mp4", "*.ts", "*.flv", "*.mkv")
$files = foreach ($p in $patterns) {
  Get-ChildItem -Path $records -Recurse -File -Filter $p -ErrorAction SilentlyContinue |
    Where-Object {
      $_.Length -gt 1024 -and
      $_.Name -like "*_$Date*" -and
      ([string]::IsNullOrWhiteSpace($Keyword) -or $_.FullName -like "*$Keyword*")
    }
}

$files = $files | Sort-Object CreationTime,FullName
if (-not $files) {
  throw "No video segments found. Date=$Date Keyword=$Keyword"
}

$safeKeyword = if ([string]::IsNullOrWhiteSpace($Keyword)) { "all" } else { ($Keyword -replace '[\\/:*?""<>|@ ]', '_') }
$out = Join-Path $mergedDir ("merged_${safeKeyword}_${Date}.ts")
$list = Join-Path $mergedDir ("merged_${safeKeyword}_${Date}_list.txt")

$lines = $files | ForEach-Object { "file '$($_.FullName.Replace("'", "'\''"))'" }
[IO.File]::WriteAllLines($list, [string[]]$lines, [Text.UTF8Encoding]::new($false))

Write-Host "Segments to merge:"
$files | ForEach-Object { Write-Host "  $($_.FullName)" }
Write-Host "Merging to: $out"

& $ffmpeg -y -f concat -safe 0 -i $list -c copy $out
if ($LASTEXITCODE -ne 0) {
  throw "ffmpeg merge failed with exit code $LASTEXITCODE"
}

Set-Content -Path (Join-Path $root "latest_video.txt") -Value $out -Encoding UTF8

$statusText = "Transcription is running. Please wait until the task finishes.`nVideo: $out`nStarted: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`n"
Set-Content -Path (Join-Path $outdir "latest_text.txt") -Value $statusText -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_timed_text.txt") -Value $statusText -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_timed_text.md") -Value ("# Transcription Running`n`n" + $statusText) -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest.srt") -Value "" -Encoding UTF8
Set-Content -Path (Join-Path $outdir "latest_segments.csv") -Value "index,start,end,text`n" -Encoding UTF8

Write-Host "Transcribing merged video..."
$log = Join-Path $outdir "latest_transcript.txt"
$oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $python (Join-Path $funclip "cli_recog.py") $out $outdir *> $log
$code = $LASTEXITCODE
$ErrorActionPreference = $oldPreference

Get-Content -Path $log -Tail 80 -Encoding UTF8
if ($code -ne 0) {
  $failText = "Transcription failed. No transcript was generated.`nVideo: $out`nFailed: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`nLog: $log`n`nPlease check the tail of latest_transcript.txt."
  Set-Content -Path (Join-Path $outdir "latest_text.txt") -Value $failText -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_timed_text.txt") -Value $failText -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_timed_text.md") -Value ("# Transcription Failed`n`n" + $failText) -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest.srt") -Value "" -Encoding UTF8
  Set-Content -Path (Join-Path $outdir "latest_segments.csv") -Value "index,start,end,text`n" -Encoding UTF8
  throw "Transcription failed with exit code $code. See $log"
}

Write-Host "Merged video: $out"
Write-Host "Timed text: $(Join-Path $outdir 'latest_timed_text.md')"


