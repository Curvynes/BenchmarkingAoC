# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 14:12:05
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 7763 64-Core Processor (4 vCPU, 15.6 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.0.2, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.1 (20ddd0171 2026-11-25), `zig`: 0.17.1, `java`: openjdk version "25.0.5.1" 2026-11-17 LTS, `javac`: javac 25.0.5.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `311932f` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 923.4 µs ± 78.3 µs | 858.8 µs | 3.53 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.57 ms ± 46.2 µs | 1.50 ms | 2.16 ms | 1.70x | `239018234` |
| Curvynes (Python) | Python 3 | 15.22 ms ± 549.4 µs | 14.57 ms | 19.41 ms | 16.49x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 922.1 µs ± 30.0 µs | 862.8 µs | 1.27 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.59 ms ± 84.3 µs | 1.51 ms | 2.75 ms | 1.72x | `136246968` |
| Curvynes (Python) | Python 3 | 14.66 ms ± 263.9 µs | 14.34 ms | 16.02 ms | 15.90x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 927.6 µs ± 48.6 µs | 866.1 µs | 1.76 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.26 ms ± 41.1 µs | 1.19 ms | 1.66 ms | 1.35x | `3681` |
| Curvynes (Python) | Python 3 | 13.01 ms ± 208.1 µs | 12.70 ms | 14.58 ms | 14.02x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.18 ms ± 35.3 µs | 1.12 ms | 1.43 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 13.81 ms ± 177.8 µs | 13.56 ms | 15.01 ms | 11.71x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.79 ms ± 115.3 µs | 1.59 ms | 3.96 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 13.43 ms ± 346.6 µs | 12.96 ms | 15.14 ms | 1.00x (fastest) | `1596` |

