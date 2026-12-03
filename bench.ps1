param(
    [int]$Day,
    [int]$Part,
    [switch]$Update,
    [switch]$Rebuild,
    [switch]$BuildOnly,
    [switch]$SkipBuild,
    [switch]$CheckOnly,
    [switch]$ChangedOnly,
    [int]$Warmup = 5,
    [int]$Runs = 20
)

$ErrorActionPreference = "Stop"

$pyArgs = @("/mnt/c/BenchmarkingAoC/scripts/bench.py")

if ($PSBoundParameters.ContainsKey("Day")) { $pyArgs += @("--day", "$Day") }
if ($PSBoundParameters.ContainsKey("Part")) { $pyArgs += @("--part", "$Part") }
if ($Update) { $pyArgs += "--update" }
if ($Rebuild) { $pyArgs += "--rebuild" }
if ($BuildOnly) { $pyArgs += "--build-only" }
if ($SkipBuild) { $pyArgs += "--skip-build" }
if ($CheckOnly) { $pyArgs += "--check-only" }
if ($ChangedOnly) { $pyArgs += "--changed-only" }
if ($PSBoundParameters.ContainsKey("Warmup")) { $pyArgs += @("--warmup", "$Warmup") }
if ($PSBoundParameters.ContainsKey("Runs")) { $pyArgs += @("--runs", "$Runs") }

$argLine = ($pyArgs | ForEach-Object { "'" + ($_ -replace "'", "'\''") + "'" }) -join " "

wsl -d Debian -- bash -lc "python3 $argLine"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
