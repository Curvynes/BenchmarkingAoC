# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 13:32:30
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 7763 64-Core Processor (4 vCPU, 15.6 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.0.2, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.1 (20ddd0171 2026-11-25), `zig`: 0.17.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `311932f` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 925.1 µs ± 43.1 µs | 854.9 µs | 2.28 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.58 ms ± 51.7 µs | 1.52 ms | 2.23 ms | 1.71x | `239018234` |
| Curvynes (Python) | Python 3 | 15.45 ms ± 576.7 µs | 14.53 ms | 17.82 ms | 16.70x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 921.2 µs ± 32.6 µs | 857.4 µs | 1.25 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.58 ms ± 53.7 µs | 1.51 ms | 2.48 ms | 1.72x | `136246968` |
| Curvynes (Python) | Python 3 | 15.53 ms ± 589.8 µs | 14.43 ms | 17.64 ms | 16.86x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 931.1 µs ± 49.4 µs | 869.0 µs | 2.83 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.26 ms ± 39.2 µs | 1.19 ms | 1.55 ms | 1.35x | `3681` |
| Curvynes (Python) | Python 3 | 13.64 ms ± 573.0 µs | 12.74 ms | 15.91 ms | 14.65x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.18 ms ± 37.2 µs | 1.13 ms | 1.49 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 14.60 ms ± 641.5 µs | 13.66 ms | 17.46 ms | 12.34x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.79 ms ± 103.2 µs | 1.59 ms | 2.62 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 14.00 ms ± 1.06 ms | 13.07 ms | 19.08 ms | 1.00x (fastest) | `1596` |

