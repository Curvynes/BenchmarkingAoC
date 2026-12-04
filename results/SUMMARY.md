# Advent of Code 2026 — Hyperfine Benchmark Summary

## Environment & Revisions

- **Generated:** 2026-12-04T13:03:04Z
- **Environment:** GitHub Actions — Ubuntu 26.04.1 LTS (`Linux 7.0.0-1020-azure`)
- **CPU:** Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 vCPU, 15.6 GiB)
- **Toolchains:** `hyperfine`: hyperfine 1.19.0, `python3`: Python 3.14.4, `ruby`: ruby 3.3.8 (2025-04-09 revision b200bad6cd) [x86_64-linux-gnu], `ruby-yjit`: ruby 4.0.10 (2026-11-19 revision a704b7cd95) +YJIT +PRISM [x86_64-linux], `lci`: lci v0.11.2, `gcc`: gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `g++`: g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `php`: PHP 8.5.4 (cli) (built: Nov 19 2026 00:22:49) (NTS), `hphp`: HolyPHP 1.1.3, `lua5.4`: Lua 5.4.8  Copyright (C) 1994-2025 Lua.org, PUC-Rio, `hcc`: hcc v0.0.17-beta, `nasm`: NASM version 3.01, `go`: go version go1.26.11 linux/amd64, `node`: v24.22.3, `bun`: 1.4.5, `sbcl`: SBCL 2.6.0.debian, `elixir`: Elixir 1.18.3 (compiled with Erlang/OTP 27), `crystal`: Crystal 1.22.3 [3462c0774] (2026-11-13), `rustc`: rustc 1.100.1 (20ddd0171 2026-11-25), `zig`: 0.17.1, `java`: openjdk version "25.0.5.1" 2026-11-17 LTS, `javac`: javac 25.0.5.1, `kotlinc`: info: kotlinc-jvm 2.5.0 (JRE 25.0.5.1+2-LTS), `dotnet`: 11.0.100

### Contestant Repositories

| Contestant | Repository | Commit | Last Commit Date |
|---|---|---|---|
| Curvynes | https://github.com/Curvynes/AdventOfCode26.git | `ee5e13c` | 2026-12-04 |
| M3M0KA | https://github.com/M3M0KA/AdventOfCode.git | `5c3c9e5` | 2026-12-04 |
| Elifoxcoder | https://github.com/Elifoxcoder/advent-of-code.git | `d9c4dbe` | 2026-12-04 |
| GTX555 | https://github.com/GTX555/adventofcode.git | `31e706a` | 2026-12-04 |
| CodeOfConduct108 | https://github.com/CodeofConduct108/AdventOfCode.git | `26978c2` | 2026-12-04 |

## Day 1 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| Curvynes (LOLCODE) *(best of 3)* | LOLCODE | `~O(N)` | 407.1 µs ± 32.1 µs | 360.6 µs | 1.33 ms | 1.00x (fastest) | `281965740` |
| M3M0KA (Rust) *(best of 8)* | Rust | `~O(N)` | 595.8 µs ± 97.3 µs | 530.0 µs | 3.72 ms | 1.46x | `57062816` |
| Elifoxcoder (HolyPHP) *(best of 7)* | HolyPHP | `~O(N log N)` | 887.9 µs ± 130.9 µs | 797.8 µs | 3.10 ms | 2.18x | `239018234` |
| GTX555 (HolyPHP) | HolyPHP | `~O(N log N)` | 1.07 ms ± 39.2 µs | 996.7 µs | 1.42 ms | 2.62x | `239018234` |
| Curvynes (Python) *(best of 6)* | Python 3 | `~O(N)` | 11.26 ms ± 553.6 µs | 10.34 ms | 13.04 ms | 27.65x | `281965740` |
| CodeOfConduct108 (Java) | Java | `~O(N log N)` | 73.86 ms ± 3.06 ms | 67.40 ms | 80.34 ms | 181.44x | `[617=7, 107=6, 551=6]` |
| GTX555 (Java) | Java | `~O(N log N)` | 82.15 ms ± 4.08 ms | 76.62 ms | 90.91 ms | 201.81x | `57062816` |

## Day 1 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Rust) *(best of 6)* | Rust | `~O(N)` | 683.6 µs ± 52.5 µs | 600.0 µs | 1.82 ms | 1.00x (fastest) | `163021374` |
| Elifoxcoder (HolyPHP) *(best of 7)* | HolyPHP | `~O(N log N)` | 912.4 µs ± 31.5 µs | 855.7 µs | 1.41 ms | 1.33x | `136246968` |
| GTX555 (HolyPHP) | HolyPHP | `~O(N log N)` | 1.09 ms ± 90.2 µs | 1.01 ms | 2.99 ms | 1.59x | `136246968` |
| Curvynes (Python) *(best of 6)* | Python 3 | `~O(N log N)` | 10.87 ms ± 1.22 ms | 9.86 ms | 24.48 ms | 15.91x | `143638748` |
| CodeOfConduct108 (Java) | Java | `~O(N log N)` | 77.97 ms ± 4.80 ms | 69.20 ms | 89.38 ms | 114.06x | `[354=1, 883=1, 911=2]` |

## Day 2 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Lua) *(best of 6)* | Lua 5.4 | `~O(N)` | 1.02 ms ± 318.5 µs | 878.0 µs | 3.31 ms | 1.00x (fastest) | `3681` |
| Curvynes (Python) *(best of 6)* | Python 3 | `~O(N)` | 10.78 ms ± 184.1 µs | 10.53 ms | 11.64 ms | 10.56x | `3773` |
| GTX555 (Python) | Python 3 | `~O(N)` | 12.95 ms ± 154.9 µs | 12.76 ms | 14.58 ms | 12.68x | `3773` |
| CodeOfConduct108 (Java) | Java | `~O(N)` | 32.28 ms ± 3.87 ms | 23.51 ms | 44.85 ms | 31.61x | `3697` |
| Elifoxcoder (HolyPHP) | HolyPHP | — | — | — | — | **Error** (Verify failed: empty stdout) | — |

## Day 2 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (Lua) *(best of 6)* | Lua 5.4 | `~O(N)` | 880.6 µs ± 42.9 µs | 801.2 µs | 1.83 ms | 1.00x (fastest) | `5935` |
| Curvynes (Python) *(best of 6)* | Python 3 | `~O(N)` | 10.74 ms ± 565.3 µs | 9.86 ms | 16.41 ms | 12.19x | `6151` |
| GTX555 (Python) | Python 3 | `~O(N log N)` | 13.48 ms ± 177.0 µs | 13.25 ms | 14.66 ms | 15.31x | `6151` |
| CodeOfConduct108 (Java) | Java | `~O(N)` | 33.10 ms ± 3.02 ms | 26.19 ms | 44.84 ms | 37.59x | `6109` |

## Day 3 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* *(best of 6)* | NASM x86-64 | `~O(N√N)` | 223.4 µs ± 25.2 µs | 197.8 µs | 635.4 µs | 1.00x (fastest) | `405` |
| Curvynes (Go) *(best of 6)* | Go | `~O(N√N)` | 1.19 ms ± 110.1 µs | 1.06 ms | 3.98 ms | 5.32x | `314` |
| Elifoxcoder (HolyPHP) *(best of 6)* | HolyPHP | `~O(N√N)` | 3.21 ms ± 53.8 µs | 3.12 ms | 3.66 ms | 14.35x | `382` |
| CodeOfConduct108 (Java) | Java | `~O(N√N)` | 53.10 ms ± 2.87 ms | 46.78 ms | 59.10 ms | 237.64x | `292` |

## Day 3 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| Curvynes (Go) *(best of 6)* | Go | `~O(N²)` | 9.33 ms ± 1.65 ms | 8.41 ms | 20.84 ms | 1.00x (fastest) | `1596` |
| M3M0KA (x86-64 ASM) *(Fully AI-generated)* *(best of 6)* | NASM x86-64 | `~O(N²)` | 115.27 ms ± 7.82 ms | 107.56 ms | 138.96 ms | 12.35x | `2433` |
| CodeOfConduct108 (Java) | Java | `~O(N²)` | 136.59 ms ± 43.30 ms | 119.08 ms | 325.17 ms | 14.64x | `1021` |

## Day 4 — Part 1

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (HolyC) | HolyC | `~O(N·L²)` | 776.9 µs ± 37.1 µs | 722.4 µs | 1.69 ms | 1.00x (fastest) | `7973` |
| Elifoxcoder (HolyPHP) *(best of 2)* | HolyPHP | `~O(N·L²)` | 3.88 ms ± 125.5 µs | 3.69 ms | 5.09 ms | 4.99x | `8048` |
| Curvynes (Ruby) *(best of 3)* | Ruby | `~O(N·L²)` | 12.67 ms ± 755.7 µs | 11.80 ms | 19.11 ms | 16.30x | `7931` |
| CodeOfConduct108 (Java) | Java | `~O(N·L³)` | 48.37 ms ± 4.95 ms | 36.98 ms | 61.58 ms | 62.26x | `8078` |

## Day 4 — Part 2

| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |
|---|---|---|---|---|---|---|---|
| M3M0KA (HolyC) | HolyC | `~O(N²)` | 777.9 µs ± 27.4 µs | 733.0 µs | 1.36 ms | 1.00x (fastest) | `1919` |
| Elifoxcoder (HolyPHP) | HolyPHP | `~O(N²)` | 86.54 ms ± 462.7 µs | 86.11 ms | 87.95 ms | 111.24x | `1846` |
| Curvynes (Ruby) | Ruby | `~O(N²)` | 159.27 ms ± 4.54 ms | 155.58 ms | 176.86 ms | 204.74x | `1591` |
| CodeOfConduct108 (Java) | Java | `~O(N² log N)` | 3.859 s ± 149.36 ms | 3.604 s | 4.157 s | 4960.34x | `1857` |

