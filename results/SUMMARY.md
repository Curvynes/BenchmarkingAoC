# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 14:37:40
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 9V74 80-Core Processor (4 vCPU, 15.6 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.0.2, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.0 (0ef1bc386 2026-11-09), `zig`: 0.17.1, `java`: openjdk version "25.0.5.1" 2026-11-17 LTS, `javac`: javac 25.0.5.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `a862b3b` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 749.3 µs ± 27.0 µs | 699.1 µs | 951.2 µs | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.24 ms ± 31.4 µs | 1.19 ms | 1.73 ms | 1.65x | `239018234` |
| Curvynes (Python) | Python 3 | 12.04 ms ± 95.0 µs | 11.85 ms | 12.42 ms | 16.07x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 741.4 µs ± 28.5 µs | 695.1 µs | 1.36 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.23 ms ± 31.1 µs | 1.18 ms | 1.76 ms | 1.66x | `136246968` |
| Curvynes (Python) | Python 3 | 11.88 ms ± 103.9 µs | 11.72 ms | 12.57 ms | 16.02x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.02 ms ± 28.1 µs | 965.0 µs | 1.57 ms | 1.00x (fastest) | `3681` |
| Curvynes (Python) | Python 3 | 10.65 ms ± 82.4 µs | 10.48 ms | 10.98 ms | 10.43x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 959.3 µs ± 28.4 µs | 896.4 µs | 1.50 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 11.21 ms ± 141.6 µs | 10.94 ms | 11.99 ms | 11.68x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.43 ms ± 59.5 µs | 1.32 ms | 2.05 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 11.36 ms ± 205.8 µs | 11.05 ms | 12.19 ms | 1.00x (fastest) | `1596` |

