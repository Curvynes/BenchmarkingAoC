#!/usr/bin/env bash
set -euo pipefail

FORCE_HPHP="${FORCE_HPHP:-0}"
OPT_ROOT="/opt/aoc-toolchains"
export DEBIAN_FRONTEND=noninteractive

mkdir -p "$OPT_ROOT" /usr/local/bin /usr/local/lib /usr/local/include

echo "[1/5] Fixing any pending dpkg state and installing apt toolchains..."
if dpkg -l holyphp 2>/dev/null | grep -q '^iF'; then
  sed -i 's/\r$//' /var/lib/dpkg/info/holyphp.postinst /var/lib/dpkg/info/holyphp.prerm /usr/lib/holyphp/*.sh 2>/dev/null || true
  dpkg --configure -a
fi

apt-get update -qq
apt-get install -y \
  hyperfine \
  python3 \
  ruby \
  gcc \
  g++ \
  php-cli \
  lua5.4 \
  nasm \
  binutils \
  sbcl \
  elixir \
  default-jdk-headless \
  nodejs \
  cmake \
  make \
  git \
  curl \
  unzip \
  xz-utils \
  ca-certificates \
  pkg-config \
  libgc-dev \
  libpcre2-dev \
  libevent-dev \
  libyaml-dev \
  libssl-dev \
  libreadline-dev

if ! command -v go >/dev/null 2>&1; then
  apt-get install -y golang-go
fi

if ! command -v rustc >/dev/null 2>&1 || ! command -v cargo >/dev/null 2>&1; then
  apt-get install -y rustc cargo
fi

RUST_VER="$(rustc --version | awk '{print $2}')"
if [ "$(printf '%s\n' '1.85.0' "$RUST_VER" | sort -V | head -n1)" != "1.85.0" ]; then
  if command -v rustup >/dev/null 2>&1; then
    rustup update stable
  fi
fi

echo "[2/5] Installing/updating HolyPHP (latest release)..."
HPHP_FALLBACK_VER="1.1.2"
HPHP_FALLBACK_URL="https://github.com/Elifoxcoder/holyphp/releases/download/v1.1.2/holyphp_1.1.2_amd64.deb"
HPHP_META="$(python3 - <<'PY' || true
import json, urllib.request
try:
    req = urllib.request.Request(
        "https://api.github.com/repos/Elifoxcoder/holyphp/releases/latest",
        headers={"User-Agent": "aoc2026-bench"},
    )
    data = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
    tag = str(data.get("tag_name", "")).lstrip("v")
    updated_at = ""
    deb_url = ""
    for a in data.get("assets", []):
        if a.get("name", "").endswith("_amd64.deb"):
            deb_url = a.get("browser_download_url", "")
            updated_at = str(a.get("updated_at", ""))
            break
    if tag and deb_url:
        print(f"{tag}|{updated_at}|{deb_url}")
except Exception:
    pass
PY
)"
if [ -n "$HPHP_META" ]; then
  HPHP_TARGET_VER="${HPHP_META%%|*}"
  HPHP_REST="${HPHP_META#*|}"
  HPHP_ASSET_UPDATED="${HPHP_REST%%|*}"
  HPHP_DEB_URL="${HPHP_REST#*|}"
else
  HPHP_TARGET_VER="$HPHP_FALLBACK_VER"
  HPHP_ASSET_UPDATED=""
  HPHP_DEB_URL="$HPHP_FALLBACK_URL"
fi
HPHP_INSTALLED_VER="$(dpkg-query -W -f='${Version}' holyphp 2>/dev/null || true)"
HPHP_RUNTIME_VER="$(hphp version 2>/dev/null | head -n 1 || true)"
HPHP_STAMP_FILE="$OPT_ROOT/.hphp-updated-at"
HPHP_RECORDED_UPDATED="$(cat "$HPHP_STAMP_FILE" 2>/dev/null || true)"
HPHP_NEEDS_INSTALL=0
if ! command -v hphp >/dev/null 2>&1 || \
   [ "$HPHP_INSTALLED_VER" != "$HPHP_TARGET_VER" ] || \
   [[ "$HPHP_RUNTIME_VER" != *"$HPHP_TARGET_VER"* ]] || \
   { [ -n "$HPHP_ASSET_UPDATED" ] && [ "$HPHP_RECORDED_UPDATED" != "$HPHP_ASSET_UPDATED" ]; } || \
   [ "$FORCE_HPHP" = "1" ]; then
  HPHP_NEEDS_INSTALL=1
fi
if [ "$HPHP_NEEDS_INSTALL" = "1" ]; then
  echo "  -> Installing HolyPHP v$HPHP_TARGET_VER (dpkg: ${HPHP_INSTALLED_VER:-none}, runtime: ${HPHP_RUNTIME_VER:-none})..."
  DEB_PATH="/tmp/holyphp_${HPHP_TARGET_VER}_amd64.deb"
  curl -fsSL "$HPHP_DEB_URL" -o "$DEB_PATH"
  if ! apt-get install -y --reinstall "$DEB_PATH"; then
    sed -i 's/\r$//' /var/lib/dpkg/info/holyphp.postinst /var/lib/dpkg/info/holyphp.prerm /usr/lib/holyphp/*.sh 2>/dev/null || true
    dpkg --configure -a
  fi
  rm -f "$DEB_PATH"
  if [ -n "$HPHP_ASSET_UPDATED" ]; then
    printf '%s\n' "$HPHP_ASSET_UPDATED" > "$HPHP_STAMP_FILE"
  fi
else
  echo "  -> HolyPHP v$HPHP_TARGET_VER already installed (updated_at: ${HPHP_ASSET_UPDATED:-unknown})."
fi

echo "[3/5] Installing custom toolchains into $OPT_ROOT..."

# Zig 0.17.1
if [ ! -x "$OPT_ROOT/zig/zig" ]; then
  echo "  -> Installing Zig 0.17.1..."
  rm -rf "$OPT_ROOT/zig" /tmp/zig.tar.xz /tmp/zig-extract
  curl -fsSL "https://ziglang.org/download/0.17.1/zig-x86_64-linux-0.17.1.tar.xz" -o /tmp/zig.tar.xz
  mkdir -p /tmp/zig-extract
  tar -xf /tmp/zig.tar.xz -C /tmp/zig-extract
  mv /tmp/zig-extract/zig-* "$OPT_ROOT/zig"
  rm -rf /tmp/zig.tar.xz /tmp/zig-extract
fi

# Crystal 1.22.3
if [ ! -x "$OPT_ROOT/crystal/bin/crystal" ]; then
  echo "  -> Installing Crystal 1.22.3..."
  rm -rf "$OPT_ROOT/crystal" /tmp/crystal.tar.gz /tmp/crystal-extract
  curl -fsSL "https://github.com/crystal-lang/crystal/releases/download/1.22.3/crystal-1.22.3-1-linux-x86_64.tar.gz" -o /tmp/crystal.tar.gz
  mkdir -p /tmp/crystal-extract
  tar -xzf /tmp/crystal.tar.gz -C /tmp/crystal-extract
  mv /tmp/crystal-extract/crystal-* "$OPT_ROOT/crystal"
  rm -rf /tmp/crystal.tar.gz /tmp/crystal-extract
fi

# Ruby 4.0.10 (YJIT enabled, portable binary from jdx/ruby)
if [ ! -x "$OPT_ROOT/ruby-yjit/bin/ruby" ]; then
  echo "  -> Installing Ruby 4.0.10 (YJIT)..."
  rm -rf "$OPT_ROOT/ruby-yjit" /tmp/ruby-yjit.tar.gz /tmp/ruby-yjit-extract
  curl -fsSL "https://github.com/jdx/ruby/releases/download/4.0.10/ruby-4.0.10.x86_64_linux.tar.gz" -o /tmp/ruby-yjit.tar.gz
  mkdir -p /tmp/ruby-yjit-extract
  tar -xzf /tmp/ruby-yjit.tar.gz -C /tmp/ruby-yjit-extract
  RUBY_BIN_FOUND="$(find /tmp/ruby-yjit-extract -maxdepth 3 -type f -name ruby -path '*/bin/ruby' | head -n 1)"
  if [ -z "$RUBY_BIN_FOUND" ]; then
    echo "ERROR: ruby binary not found inside extracted archive" >&2
    exit 1
  fi
  RUBY_ROOT_FOUND="$(dirname "$(dirname "$RUBY_BIN_FOUND")")"
  mv "$RUBY_ROOT_FOUND" "$OPT_ROOT/ruby-yjit"
  rm -rf /tmp/ruby-yjit.tar.gz /tmp/ruby-yjit-extract
fi

# Kotlin 2.5.0
if [ ! -x "$OPT_ROOT/kotlinc/bin/kotlinc" ]; then
  echo "  -> Installing Kotlin 2.5.0..."
  rm -rf "$OPT_ROOT/kotlinc" /tmp/kotlin.zip /tmp/kotlin-extract
  curl -fsSL "https://github.com/JetBrains/kotlin/releases/download/v2.5.0/kotlin-compiler-2.5.0.zip" -o /tmp/kotlin.zip
  mkdir -p /tmp/kotlin-extract
  unzip -q /tmp/kotlin.zip -d /tmp/kotlin-extract
  mv /tmp/kotlin-extract/kotlinc "$OPT_ROOT/kotlinc"
  rm -rf /tmp/kotlin.zip /tmp/kotlin-extract
fi

# Bun 1.4.5 (TypeScript & fast JS runtime)
if [ ! -x "$OPT_ROOT/bun/bun" ]; then
  echo "  -> Installing Bun 1.4.5..."
  rm -rf "$OPT_ROOT/bun" /tmp/bun.zip /tmp/bun-extract
  curl -fsSL "https://github.com/oven-sh/bun/releases/download/bun-v1.4.5/bun-linux-x64.zip" -o /tmp/bun.zip
  mkdir -p /tmp/bun-extract "$OPT_ROOT/bun"
  unzip -q /tmp/bun.zip -d /tmp/bun-extract
  mv /tmp/bun-extract/bun-linux-x64/bun "$OPT_ROOT/bun/bun"
  chmod +x "$OPT_ROOT/bun/bun"
  rm -rf /tmp/bun.zip /tmp/bun-extract
fi

# LOLCODE (lci)
if [ ! -x "$OPT_ROOT/lci/bin/lci" ]; then
  echo "  -> Building LOLCODE interpreter (lci)..."
  rm -rf "$OPT_ROOT/lci" /tmp/lci-src
  git clone --depth 1 https://github.com/justinmeza/lci.git /tmp/lci-src
  cmake -S /tmp/lci-src -B /tmp/lci-src/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
  cmake --build /tmp/lci-src/build -j"$(nproc)"
  mkdir -p "$OPT_ROOT/lci/bin"
  cp /tmp/lci-src/build/lci "$OPT_ROOT/lci/bin/lci"
  chmod +x "$OPT_ROOT/lci/bin/lci"
  rm -rf /tmp/lci-src
fi

# HolyC (hcc from Jamesbarford/holyc-lang)
if [ ! -x "$OPT_ROOT/holyc/bin/hcc" ] || [ ! -f "$OPT_ROOT/holyc/lib/libtos.a" ]; then
  echo "  -> Building HolyC compiler (hcc)..."
  rm -rf "$OPT_ROOT/holyc" /tmp/holyc-src
  git clone --depth 1 https://github.com/Jamesbarford/holyc-lang.git /tmp/holyc-src
  mkdir -p "$OPT_ROOT/holyc/include" "$OPT_ROOT/holyc/lib" "$OPT_ROOT/holyc/bin"
  make -C /tmp/holyc-src -j"$(nproc)" INSTALL_PREFIX="$OPT_ROOT/holyc"
  make -C /tmp/holyc-src INSTALL_PREFIX="$OPT_ROOT/holyc" install
  if [ ! -f "$OPT_ROOT/holyc/lib/libtos.a" ]; then
    cp /tmp/holyc-src/src/holyc-lib/tos.HH "$OPT_ROOT/holyc/include/"
    (cd /tmp/holyc-src/src/holyc-lib && "$OPT_ROOT/holyc/bin/hcc" -fPIC -lib tos --install-dir="$OPT_ROOT/holyc" ./all.HC)
  fi
  rm -rf /tmp/holyc-src
fi

# Ensure symlinks exist (critical on CI cache restore)
ln -sf "$OPT_ROOT/zig/zig" /usr/local/bin/zig
ln -sf "$OPT_ROOT/crystal/bin/crystal" /usr/local/bin/crystal
ln -sf "$OPT_ROOT/crystal/bin/shards" /usr/local/bin/shards
ln -sf "$OPT_ROOT/ruby-yjit/bin/ruby" /usr/local/bin/ruby-yjit
ln -sf "$OPT_ROOT/kotlinc/bin/kotlinc" /usr/local/bin/kotlinc
ln -sf "$OPT_ROOT/kotlinc/bin/kotlin" /usr/local/bin/kotlin
ln -sf "$OPT_ROOT/bun/bun" /usr/local/bin/bun
ln -sf "$OPT_ROOT/lci/bin/lci" /usr/local/bin/lci
ln -sf "$OPT_ROOT/holyc/bin/hcc" /usr/local/bin/hcc
if [ -f "$OPT_ROOT/holyc/lib/libtos.a" ]; then
  ln -sf "$OPT_ROOT/holyc/lib/libtos.a" /usr/local/lib/libtos.a
fi
if [ -f "$OPT_ROOT/holyc/include/tos.HH" ]; then
  ln -sf "$OPT_ROOT/holyc/include/tos.HH" /usr/local/include/tos.HH
fi
ldconfig 2>/dev/null || true

echo "[4/5] Checking C# / .NET SDK (dotnet)..."
if ! command -v dotnet >/dev/null 2>&1; then
  if [ ! -x "$OPT_ROOT/dotnet/dotnet" ]; then
    echo "  -> Installing .NET LTS SDK..."
    curl -fsSL https://dot.net/v1/dotnet-install.sh -o /tmp/dotnet-install.sh
    bash /tmp/dotnet-install.sh --channel LTS --install-dir "$OPT_ROOT/dotnet"
    rm -f /tmp/dotnet-install.sh
  fi
  ln -sf "$OPT_ROOT/dotnet/dotnet" /usr/local/bin/dotnet
fi

echo "[5/5] Verifying installed toolchain versions..."
for pair in \
  "hyperfine|hyperfine --version" \
  "python3|python3 --version" \
  "ruby|ruby -v" \
  "ruby-yjit|ruby-yjit --yjit -v" \
  "lci|lci -v" \
  "gcc|gcc --version" \
  "g++|g++ --version" \
  "php|php -v" \
  "hphp|hphp version" \
  "lua5.4|lua5.4 -v" \
  "hcc|hcc --version" \
  "nasm|nasm -v" \
  "go|go version" \
  "node|node -v" \
  "bun|bun --version" \
  "sbcl|sbcl --version" \
  "elixir|elixir --version" \
  "crystal|crystal -v" \
  "rustc|rustc --version" \
  "zig|zig version" \
  "java|java -version" \
  "javac|javac -version" \
  "kotlinc|kotlinc -version" \
  "dotnet|dotnet --version"
do
  name="${pair%%|*}"
  cmd="${pair#*|}"
  raw="$(bash -lc "$cmd" 2>&1 || true)"
  if [ "$name" = "elixir" ]; then
    ver="$(printf '%s\n' "$raw" | grep -E '^Elixir' | head -n 1 || printf '%s\n' "$raw" | head -n 1)"
  else
    ver="$(printf '%s\n' "$raw" | head -n 1)"
  fi
  printf "  %-10s : %s\n" "$name" "$ver"
done
