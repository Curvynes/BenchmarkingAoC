# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 14:07:36
- **Environment:** WSL2 Debian (`Linux 6.18.33.2-microsoft-standard-WSL2`)
- **CPU:** AMD Ryzen AI 9 HX PRO 370 w/ Radeon 890M
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.13.5, `go`: go version go1.24.4 linux/amd64, `rustc`: rustc 1.85.1 (4eb161250 2025-03-15) (built from a source tarball), `lua5.4`: Lua 5.4.7  Copyright (C) 1994-2024 Lua.org, PUC-Rio, `nasm`: NASM version 2.16.03, `hphp`: HolyPHP 1.0.2

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `311932f` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 820.9 µs ± 112.8 µs | 705.5 µs | 2.47 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.12 ms ± 123.6 µs | 1.01 ms | 2.56 ms | 1.37x | `239018234` |
| Curvynes (Python) | Python 3 | 9.53 ms ± 589.2 µs | 8.58 ms | 12.18 ms | 11.61x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 804.6 µs ± 98.2 µs | 709.2 µs | 1.86 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.11 ms ± 113.6 µs | 1.02 ms | 2.25 ms | 1.38x | `136246968` |
| Curvynes (Python) | Python 3 | 9.29 ms ± 443.4 µs | 8.51 ms | 12.55 ms | 11.55x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 803.5 µs ± 93.0 µs | 725.2 µs | 1.75 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.04 ms ± 105.0 µs | 950.5 µs | 2.02 ms | 1.29x | `3681` |
| Curvynes (Python) | Python 3 | 8.23 ms ± 351.9 µs | 7.58 ms | 9.60 ms | 10.25x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 988.9 µs ± 106.0 µs | 909.0 µs | 2.17 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 8.63 ms ± 405.9 µs | 8.08 ms | 10.75 ms | 8.73x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.72 ms ± 173.4 µs | 1.36 ms | 2.83 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 9.07 ms ± 569.7 µs | 8.33 ms | 13.14 ms | 1.00x (fastest) | `1596` |

