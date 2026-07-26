$ErrorActionPreference = "Stop"
$setup = Join-Path $PSScriptRoot "setup_environment.ps1"
if (-not (Test-Path -LiteralPath $setup)) {
  throw "Environment setup script not found: $setup"
}
& powershell -ExecutionPolicy Bypass -File $setup
exit $LASTEXITCODE


