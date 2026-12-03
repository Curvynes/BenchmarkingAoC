# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03T15:39:21Z
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 7763 64-Core Processor (4 vCPU, 15.6 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.1.2, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.1 (20ddd0171 2026-11-25), `zig`: 0.17.1, `java`: openjdk version "25.0.5.1" 2026-11-17 LTS, `javac`: javac 25.0.5.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `6d55b2d` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `774c9bd` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `bc0cbae` | 2026-12-03 |
| GTX555 | https://github.com/GTX555/adventofcode.git | `a7e2f22` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Rust) *(best of 4)* | Rust | `~O(N)` | 683.1 µs ± 46.8 µs | 564.5 µs | 1.36 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) *(best of 4)* | HolyPHP | `~O(N log N)` | 1.04 ms ± 60.8 µs | 936.9 µs | 2.19 ms | 1.53x | `239018234` |
| Curvynes (Python) *(best of 4)* | Python 3 | `~O(N)` | 12.06 ms ± 216.5 µs | 11.81 ms | 13.33 ms | 17.66x | `281965740` |
| GTX555 (Python) *(best of 4)* | Python 3 | `~O(N)` | 12.12 ms ± 168.3 µs | 11.84 ms | 12.91 ms | 17.74x | `57062816` |

## Day 1 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Rust) *(best of 4)* | Rust | `~O(N)` | 683.6 µs ± 52.5 µs | 600.0 µs | 1.82 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) *(best of 4)* | HolyPHP | `~O(N log N)` | 1.04 ms ± 27.7 µs | 984.1 µs | 1.23 ms | 1.52x | `136246968` |
| GTX555 (Python) *(best of 4)* | Python 3 | `~O(N log N)` | 11.90 ms ± 187.8 µs | 11.61 ms | 13.71 ms | 17.41x | `163021374` |
| Curvynes (Python) *(best of 4)* | Python 3 | `~O(N log N)` | 12.08 ms ± 265.3 µs | 11.72 ms | 13.82 ms | 17.67x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Lua) *(best of 4)* | Lua 5.4 | `~O(N)` | 1.03 ms ± 47.9 µs | 888.9 µs | 1.99 ms | 1.00x (fastest) | `3681` |
| Curvynes (Python) *(best of 4)* | Python 3 | `~O(N)` | 10.78 ms ± 184.1 µs | 10.53 ms | 11.64 ms | 10.45x | `3773` |
| Elifoxcoder (HolyPHP) | HolyPHP | — | — | — | — | **Error** (Verify failed: empty stdout) | — |

## Day 2 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Lua) *(best of 4)* | Lua 5.4 | `~O(N)` | 958.2 µs ± 58.1 µs | 813.4 µs | 2.28 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) *(best of 4)* | Python 3 | `~O(N)` | 11.40 ms ± 180.2 µs | 11.13 ms | 12.43 ms | 11.90x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* *(best of 4)* | NASM x86-64 | `~O(N√N)` | 280.4 µs ± 28.7 µs | 252.2 µs | 893.7 µs | 1.00x (fastest) | `405` |
| Curvynes (Go) *(best of 4)* | Go | `~O(N√N)` | 1.46 ms ± 105.5 µs | 1.24 ms | 2.45 ms | 5.21x | `314` |
| Elifoxcoder (HolyPHP) *(best of 3)* | HolyPHP | `~O(N√N)` | 5.65 ms ± 189.3 µs | 5.46 ms | 7.56 ms | 20.13x | `382` |

## Day 3 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| Curvynes (Go) *(best of 4)* | Go | `~O(N²)` | 11.51 ms ± 230.1 µs | 11.08 ms | 12.20 ms | 1.00x (fastest) | `1596` |
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* *(best of 4)* | NASM x86-64 | `~O(N²)` | 187.89 ms ± 580.9 µs | 187.16 ms | 189.34 ms | 16.32x | `2433` |

