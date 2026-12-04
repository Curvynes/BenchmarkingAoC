# Advent of Code 2026 — Hyperfine Benchmarking Harness

Benchmarks AoC 2026 submissions from **Curvynes**, **M3M0KA**, **Elifoxcoder**, **GTX555**, and **CodeOfConduct108** side-by-side using [Hyperfine](https://github.com/sharkdp/hyperfine) inside WSL2 (Debian 13), ensuring native Linux ELF64 support (including x86-64 NASM assembly) and minimal filesystem/process overhead.

## Repositories Benchmarked

- **Curvynes:** https://github.com/Curvynes/AdventOfCode26
- **M3M0KA:** https://github.com/M3M0KA/AdventOfCode
- **Elifoxcoder:** https://github.com/Elifoxcoder/advent-of-code (HolyPHP / `hphp.ch`)
- **GTX555:** https://github.com/GTX555/adventofcode
- **CodeOfConduct108:** https://github.com/CodeofConduct108/AdventOfCode

## 1. One-Time Setup

Run the setup script from PowerShell in `C:\BenchmarkingAoC`:

```powershell
.\setup-wsl.ps1
```

This invokes [`scripts/install-toolchains.sh`](scripts/install-toolchains.sh) inside the `Debian` WSL2 distribution to install `hyperfine` and all supported language toolchains:

- **Python** (`python3`)
- **Ruby** (`ruby-yjit` — Ruby 4.0.10 with YJIT, plus system `ruby`)
- **LOLCAT / LOLCODE** (`lci`, built from source)
- **C** (`gcc`)
- **C++** (`g++`)
- **PHP** (`php`)
- **HolyPHP** (`hphp` v1.1.2)
- **Lua** (`lua5.4`)
- **HolyC** (`hcc`, built from `Jamesbarford/holyc-lang`)
- **ASM** (`nasm` + `ld`)
- **Go** (`go`)
- **JavaScript / TypeScript** (`node` + `bun`)
- **Lisp** (`sbcl`)
- **Elixir** (`elixir`)
- **Crystal** (`crystal`)
- **Rust** (`rustc` / `cargo`)
- **Zig** (`zig`)
- **Java** (`javac` / `java`)
- **Kotlin** (`kotlinc` + `java`)
- **C#** (`dotnet` LTS SDK)

## 2. Running Benchmarks

```powershell
# Clone/build/verify and benchmark all configured days & parts
.\bench.ps1

# Pull latest commits and rebenchmark ONLY submissions whose files changed
.\bench.ps1 -Update -ChangedOnly

# Pull latest commits and force-rebenchmark ALL configured submissions
.\bench.ps1 -Update -Rebuild

# Benchmark only Day 1 (both parts) or a specific day & part
.\bench.ps1 -Day 1
.\bench.ps1 -Day 3 -Part 1

# Verify outputs only (no Hyperfine timing)
.\bench.ps1 -CheckOnly

# Customize warmup and minimum runs
.\bench.ps1 -Warmup 10 -Runs 50
```

## 3. Results

- [`results/SUMMARY.md`](results/SUMMARY.md): Consolidated report with hardware/toolchain metadata, repository commit SHAs, verified outputs, and sorted best-ever comparison tables.
- [`results/history.json`](results/history.json): Persistent per-entry benchmark run history used to retain each contestant's fastest recorded mean across rebenchmarks.
- [`results/state.json`](results/state.json): Consolidated JSON state consumed by the static leaderboard generator (including best-ever entries and expandable run history).
- `results/day<D>_part<P>.md` & `results/day<D>_part<P>.json`: Raw Hyperfine Markdown and JSON exports per puzzle.

## 4. GitHub Pages Leaderboard & Auto-Updates

- **Live Leaderboard:** https://curvynes.github.io/BenchmarkingAoC/ (rendered from Markdown via standalone `rustdoc index.md` by [`scripts/build_site.py`](scripts/build_site.py) into `dist/`, with expandable run history, Big-O complexity tags, and a **Hall of Shame** tab for ≥ 25× slower or honorary absurd matchups).
- **Automated 30-Minute Schedule:** [`.github/workflows/benchmark-and-deploy.yml`](.github/workflows/benchmark-and-deploy.yml) runs every 30 minutes (`*/30 * * * *`), checks `git ls-remote` on all configured contestant repositories, runs Hyperfine incrementally (`--changed-only`) on only the submissions whose tracked files changed, commits/pushes updated `results/` back to `main`, and deploys `dist/` to GitHub Pages.

To preview the generated leaderboard locally:

```powershell
python .\scripts\build_site.py
```

## 5. Adding Days 4–12

Add entries to [`benchmarks.json`](benchmarks.json) under `"puzzles"`. Supported `"build.type"` values:

- `python_copy`: Copies a `.py` file and stages inputs, rewriting hardcoded `C:\AdventOfCode26\...` paths automatically.
- `ruby_copy`: Stages a `.rb` file for `ruby-yjit --disable-gems --yjit`.
- `lolcode_copy`: Stages a `.lol` file for `lci`.
- `lolcode_build`: Compiles a `.lol` file to C via `scripts/lolc.py` and builds a native binary with `gcc -O3 -march=native`.
- `php_copy`: Stages a `.php` file for `php`.
- `lua_copy`: Stages a `.lua` file for `lua5.4`.
- `js_copy` / `ts_copy`: Stages a `.js` or `.ts` file (defaults to `node` for JS and `bun` for TS; override with `"runtime"`).
- `lisp_copy`: Stages a `.lisp` file for `sbcl --script`.
- `elixir_copy`: Stages a `.exs` file for `elixir`.
- `c_build`: Compiles a C source file with `gcc -O3 -march=native ... -lm`.
- `cpp_build`: Compiles a C++ source file with `g++ -O3 -std=c++23 -march=native ...`.
- `holyc_build`: Compiles a HolyC `.HC` file with `hcc -O`.
- `go_build`: Compiles a Go source file with `go build`.
- `crystal_build`: Compiles a Crystal `.cr` file with `crystal build --release`.
- `cargo_release`: Compiles a Cargo project with `cargo build --release` (target dir cached on Linux ext4).
- `zig_build`: Compiles a Zig `.zig` file with `zig build-exe -OReleaseFast`.
- `java_build`: Compiles Java source(s) (`"source"` or `"source_dir"`) with `javac` and runs via `java -cp ... <main_class>`.
- `kotlin_build`: Compiles a Kotlin `.kt` file with `kotlinc -include-runtime` and runs via `java -jar`.
- `dotnet_release`: Builds a C# `.csproj` with `dotnet build -c Release` and runs via `dotnet`.
- `nasm_elf64`: Assembles and links a Linux x86-64 NASM file via `nasm -f elf64` + `ld`.
- `hphp_build`: Stages a standalone HolyPHP project and compiles `"source"` directly via `hphp build`.
- `hphp_wrapper`: Generates a non-interactive wrapper calling `import_name` / `call`, compiles a native binary via `hphp build`.
- `custom`: Runs arbitrary shell build `commands` and executes `run_cmd`.

All build types accept optional `"cwd_files"` (each entry may also specify `"repo"` to stage an input from another configured repo), `"arg_file"`, and `"args"`.
