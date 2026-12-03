param(
    [switch]$ForceHphp
)

$ErrorActionPreference = "Stop"

$forceFlag = if ($ForceHphp) { "1" } else { "0" }

$bashScript = @'
set -euo pipefail
FORCE_HPHP="__FORCE_HPHP__"

export DEBIAN_FRONTEND=noninteractive

echo "[1/4] Updating apt package index..."
apt-get update -qq

if dpkg -l holyphp 2>/dev/null | grep -q '^iF'; then
    echo "Fixing upstream CRLF line endings in pending holyphp package scripts..."
    sed -i 's/\r$//' /var/lib/dpkg/info/holyphp.postinst /var/lib/dpkg/info/holyphp.prerm /usr/lib/holyphp/*.sh 2>/dev/null || true
    dpkg --configure -a
fi

echo "[2/4] Installing required toolchains and hyperfine..."
apt-get install -y \
    hyperfine \
    python3 \
    golang-go \
    rustc \
    cargo \
    lua5.4 \
    nasm \
    binutils \
    gcc \
    git \
    curl \
    ca-certificates

echo "[3/4] Checking HolyPHP (hphp)..."
if ! command -v hphp >/dev/null 2>&1 || [ "$FORCE_HPHP" = "1" ]; then
    DEB_URL="https://github.com/Elifoxcoder/holyphp/releases/download/v1.1.0/holyphp_1.1.0_amd64.deb"
    DEB_PATH="/tmp/holyphp_1.1.0_amd64.deb"
    echo "Downloading HolyPHP v1.1.0 from $DEB_URL..."
    curl -fsSL "$DEB_URL" -o "$DEB_PATH"
    if ! apt-get install -y "$DEB_PATH"; then
        echo "Fixing upstream CRLF line endings in holyphp package scripts..."
        sed -i 's/\r$//' /var/lib/dpkg/info/holyphp.postinst /var/lib/dpkg/info/holyphp.prerm /usr/lib/holyphp/*.sh 2>/dev/null || true
        dpkg --configure -a
    fi
    rm -f "$DEB_PATH"
else
    if dpkg -l holyphp 2>/dev/null | grep -q '^iF'; then
        sed -i 's/\r$//' /var/lib/dpkg/info/holyphp.postinst /var/lib/dpkg/info/holyphp.prerm /usr/lib/holyphp/*.sh 2>/dev/null || true
        dpkg --configure -a
    fi
    echo "HolyPHP is already installed: $(hphp version 2>/dev/null || hphp --version 2>/dev/null || echo 'present')"
fi

echo "[4/4] Verifying installed tool versions..."
echo "  hyperfine : $(hyperfine --version)"
echo "  python3   : $(python3 --version)"
echo "  go        : $(go version)"
echo "  rustc     : $(rustc --version)"
echo "  cargo     : $(cargo --version)"
echo "  lua       : $(lua5.4 -v)"
echo "  nasm      : $(nasm -v)"
echo "  ld        : $(ld --version | head -n 1)"
echo "  gcc       : $(gcc --version | head -n 1)"
echo "  hphp      : $(hphp version 2>/dev/null || hphp --version 2>/dev/null || echo 'unknown')"
'@

$bashScript = $bashScript.Replace("__FORCE_HPHP__", $forceFlag) -replace "`r`n", "`n"

$bytes = [System.Text.Encoding]::UTF8.GetBytes($bashScript)
$b64 = [Convert]::ToBase64String($bytes)

wsl -u root -d Debian -- bash -lc "echo '$b64' | base64 -d | bash"
if ($LASTEXITCODE -ne 0) {
    throw "WSL setup failed with exit code $LASTEXITCODE"
}

Write-Host "`nWSL2 Debian benchmarking environment is ready." -ForegroundColor Green
