# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 14:19:48
- **Environment:** WSL2 Debian (`Linux 6.18.33.2-microsoft-standard-WSL2`)
- **CPU:** AMD Ryzen AI 9 HX PRO 370 w/ Radeon 890M
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.13.5, `ruby`: ruby 3.3.14 (2026-11-19 revision f4c37f481b) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Debian 14.2.0-19) 14.2.0, `g++`: g++ (Debian 14.2.0-19) 14.2.0, `php`: PHP 8.4.28 (cli) (built: Nov 18 2026 10:55:31) (NTS), `hphp`: HolyPHP 1.0.2, `lua5.4`: Lua 5.4.7  Copyright (C) 1994-2024 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 2.16.03, `go`: go version go1.24.4 linux/amd64, `node`: v20.19.2, `bun`: 1.4.5, `sbcl`: SBCL 2.5.2.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.85.1 (4eb161250 2025-03-15) (built from a source tarball), `zig`: 0.17.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 21.0.13.1+2-1-deb13u1-Debian), `dotnet`: 10.0.404

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `1370124` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `f4469ed` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `311932f` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 818.4 µs ± 116.6 µs | 719.1 µs | 3.82 ms | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.13 ms ± 135.5 µs | 1.02 ms | 2.29 ms | 1.39x | `239018234` |
| Curvynes (Python) | Python 3 | 9.83 ms ± 527.3 µs | 8.85 ms | 12.15 ms | 12.01x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 820.2 µs ± 108.1 µs | 726.7 µs | 1.92 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 1.13 ms ± 132.4 µs | 1.03 ms | 2.37 ms | 1.38x | `136246968` |
| Curvynes (Python) | Python 3 | 10.10 ms ± 677.4 µs | 9.03 ms | 12.77 ms | 12.32x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Elifoxcoder (HolyPHP) | HolyPHP | 826.8 µs ± 113.4 µs | 721.9 µs | 2.02 ms | 1.00x (fastest) | `3564` |
| M3M0KA (Lua) | Lua 5.4 | 1.06 ms ± 110.0 µs | 970.0 µs | 2.18 ms | 1.29x | `3681` |
| Curvynes (Python) | Python 3 | 8.40 ms ± 344.6 µs | 7.78 ms | 10.01 ms | 10.16x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 1.02 ms ± 122.7 µs | 907.1 µs | 2.35 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 9.01 ms ± 489.2 µs | 8.10 ms | 11.09 ms | 8.87x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 1.84 ms ± 277.5 µs | 1.40 ms | 3.64 ms | 1.00x (fastest) | `314` |
| ~~M3M0KA (x86-64 ASM)~~ | NASM x86-64 | — | — | — | **Disqualified** (AI-generated) | — |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 9.19 ms ± 525.4 µs | 8.39 ms | 13.25 ms | 1.00x (fastest) | `1596` |

