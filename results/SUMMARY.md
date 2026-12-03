# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 13:09:40
- **Environment:** WSL2 Debian (`Linux 7.0.0-1020-azure`)
- **CPU:** AMD EPYC 9V74 80-Core Processor
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `go`: go version go1.26.11 linux/amd64, `rustc`: rustc 1.100.0 (0ef1bc386 2026-11-09), `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `nasm`: NASM version 3.01, `hphp`: HolyPHP 1.0.2

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `311932f` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 976.4 µs ± 40.5 µs | 908.2 µs | 2.23 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.70 ms ± 75.8 µs | 1.61 ms | 4.02 ms | 1.74x | `239018234` |
| Curvynes (Python) | Python 3 | 15.67 ms ± 180.8 µs | 15.31 ms | 16.37 ms | 16.05x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 978.7 µs ± 34.8 µs | 903.1 µs | 1.40 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.72 ms ± 184.9 µs | 1.61 ms | 5.83 ms | 1.75x | `136246968` |
| Curvynes (Python) | Python 3 | 15.62 ms ± 328.0 µs | 15.25 ms | 18.93 ms | 15.96x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 983.4 µs ± 38.9 µs | 920.1 µs | 1.68 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.35 ms ± 95.0 µs | 1.27 ms | 3.85 ms | 1.38x | `3681` |
| Curvynes (Python) | Python 3 | 14.02 ms ± 279.9 µs | 13.53 ms | 14.87 ms | 14.25x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.28 ms ± 96.9 µs | 1.21 ms | 3.43 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 15.09 ms ± 657.9 µs | 14.52 ms | 20.77 ms | 11.82x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.93 ms ± 96.6 µs | 1.77 ms | 3.26 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 15.00 ms ± 366.5 µs | 14.41 ms | 17.73 ms | 1.00x (fastest) | `1596` |

