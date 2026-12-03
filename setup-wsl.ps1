param(
    [switch]$ForceHphp
)

$ErrorActionPreference = "Stop"

$forceFlag = if ($ForceHphp) { "1" } else { "0" }

wsl -u root -d Debian -- bash -lc "FORCE_HPHP=$forceFlag bash <(tr -d '\r' < /mnt/c/BenchmarkingAoC/scripts/install-toolchains.sh)"
if ($LASTEXITCODE -ne 0) {
    throw "WSL setup failed with exit code $LASTEXITCODE"
}

Write-Host "`nWSL2 Debian benchmarking environment is ready." -ForegroundColor Green
