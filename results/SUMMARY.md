# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-03 14:59:05
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1018-aws`)
- **CPU:** Intel(R) Xeon(R) 6975P-C (4 vCPU, 15.3 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.1.0, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.1 (20ddd0171 2026-11-25), `zig`: 0.17.1, `java`: openjdk version "25.0.5.1" 2026-11-17 LTS, `javac`: javac 25.0.5.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `0a2e02d` | 2026-12-03 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `774c9bd` | 2026-12-03 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `a862b3b` | 2026-12-03 |

## Day 1 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 582.8 µs ± 37.3 µs | 530.5 µs | 970.6 µs | 1.00x (fastest) | `57062816` |
| Elifoxcoder (HolyPHP) | HolyPHP | 865.7 µs ± 39.6 µs | 798.5 µs | 1.36 ms | 1.49x | `239018234` |
| Curvynes (Python) | Python 3 | 10.53 ms ± 197.2 µs | 10.27 ms | 11.41 ms | 18.06x | `281965740` |

## Day 1 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Rust) | Rust | 577.2 µs ± 36.0 µs | 521.9 µs | 1.01 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) | HolyPHP | 858.4 µs ± 35.1 µs | 795.3 µs | 1.23 ms | 1.49x | `136246968` |
| Curvynes (Python) | Python 3 | 10.52 ms ± 152.4 µs | 10.31 ms | 11.43 ms | 18.22x | `143638748` |

## Day 2 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 838.2 µs ± 31.6 µs | 768.0 µs | 1.26 ms | 1.00x (fastest) | `3681` |
| Curvynes (Python) | Python 3 | 9.26 ms ± 136.3 µs | 9.07 ms | 9.93 ms | 11.04x | `3773` |

## Day 2 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (Lua) | Lua 5.4 | 782.0 µs ± 32.7 µs | 713.5 µs | 1.01 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) | Python 3 | 9.88 ms ± 144.0 µs | 9.66 ms | 10.67 ms | 12.63x | `6151` |

## Day 3 — Part 1

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* | NASM x86-64 | 296.2 µs ± 23.0 µs | 252.0 µs | 736.6 µs | 1.00x (fastest) | `405` |
| Curvynes (Go) | Go | 1.14 ms ± 51.4 µs | 1.02 ms | 2.43 ms | 3.84x | `314` |

## Day 3 — Part 2

| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|
| Curvynes (Go) | Go | 10.99 ms ± 157.7 µs | 10.63 ms | 12.54 ms | 1.00x (fastest) | `1596` |
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* | NASM x86-64 | 112.03 ms ± 494.5 µs | 111.37 ms | 113.49 ms | 10.20x | `2433` |

