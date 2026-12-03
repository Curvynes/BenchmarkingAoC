# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 13:24:52
- **Environment:** WSL2 Debian (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 7763 64-Core Processor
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
| M3M0KA (Rust) | Rust | 918.6 µs ± 32.2 µs | 859.7 µs | 1.31 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.58 ms ± 43.2 µs | 1.51 ms | 2.21 ms | 1.72x | `239018234` |
| Curvynes (Python) | Python 3 | 15.38 ms ± 441.5 µs | 14.73 ms | 16.58 ms | 16.75x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 931.8 µs ± 74.4 µs | 865.4 µs | 2.19 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.59 ms ± 98.6 µs | 1.52 ms | 3.12 ms | 1.71x | `136246968` |
| Curvynes (Python) | Python 3 | 15.45 ms ± 476.3 µs | 14.70 ms | 19.13 ms | 16.58x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 936.2 µs ± 44.2 µs | 868.4 µs | 1.87 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.27 ms ± 67.9 µs | 1.19 ms | 2.18 ms | 1.36x | `3681` |
| Curvynes (Python) | Python 3 | 13.86 ms ± 388.2 µs | 13.09 ms | 15.93 ms | 14.80x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.19 ms ± 47.2 µs | 1.12 ms | 2.07 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 14.21 ms ± 229.3 µs | 13.82 ms | 15.32 ms | 11.92x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.76 ms ± 127.1 µs | 1.59 ms | 3.61 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 13.38 ms ± 335.2 µs | 12.96 ms | 15.87 ms | 1.00x (fastest) | `1596` |

