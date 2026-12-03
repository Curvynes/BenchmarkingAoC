#!/usr/bin/env python3
"""Generate the AoC 2026 benchmark leaderboard using the real `rustdoc` tool."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent.parent
STATE_PATH = WORKSPACE / "results" / "state.json"
DIST_DIR = WORKSPACE / "dist"


def to_wsl_path(win_path: Path) -> str:
    resolved = win_path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    rel = resolved.as_posix().split(":", 1)[1]
    return f"/mnt/{drive}{rel}"


def fmt_time(seconds: float) -> str:
    ms = seconds * 1000.0
    if ms < 1.0:
        return f"{seconds * 1_000_000.0:.1f} µs"
    if ms < 1000.0:
        return f"{ms:.2f} ms"
    return f"{seconds:.3f} s"


def repo_web_url(repo_url: str) -> str:
    base = repo_url.rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    return base


def repo_slug(repo_url: str) -> str:
    web = repo_web_url(repo_url)
    m = re.match(r"^https?://[^/]+/(.+)$", web)
    return m.group(1) if m else web


def repo_commit_url(repo_url: str, full_sha: str) -> str:
    return f"{repo_web_url(repo_url)}/commit/{full_sha}"


def to_pascal_case(raw: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", raw)
    if not parts:
        return "Contestant"
    out = "".join(p[0].upper() + p[1:].lower() for p in parts)
    if out[0].isdigit():
        out = "C" + out
    return out


def to_upper_snake(raw: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", raw)
    if not parts:
        return "ITEM"
    out = "_".join(p.upper() for p in parts)
    if out[0].isdigit():
        out = "C_" + out
    return out


def md_escape(value: Any) -> str:
    """Escape text for safe inclusion inside rustdoc Markdown table cells."""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    text = text.replace("\\", "\\\\")
    text = text.replace("|", "\\|")
    text = text.replace("[", "\\[").replace("]", "\\]")
    text = text.replace("`", "'")
    return text


def rust_str(value: Any) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def contestant_display_name(
    entry: dict[str, Any], repos: dict[str, dict[str, Any]]
) -> str:
    ckey = entry.get("contestant", "")
    if ckey in repos and repos[ckey].get("name"):
        return repos[ckey]["name"]
    label = entry.get("label", ckey)
    return re.sub(r"\s*\([^)]*\)\s*$", "", label).strip() or ckey


def compute_standings(state: dict[str, Any]) -> list[dict[str, Any]]:
    repos = state.get("repos", {})
    puzzles = state.get("puzzles", [])

    stats: dict[str, dict[str, Any]] = {}
    for key, info in repos.items():
        stats[key] = {
            "key": key,
            "name": info["name"],
            "struct_name": to_pascal_case(info["name"]),
            "wins": 0,
            "ranked": 0,
            "disqualified": 0,
            "ratios": [],
            "url": info["url"],
            "sha": info["sha"],
            "full_sha": info.get("full_sha", info["sha"]),
            "commit_date": info.get("commit_date", ""),
            "commit_message": info.get("commit_message", ""),
        }

    for puzzle in puzzles:
        for entry in puzzle.get("entries", []):
            ckey = entry.get("contestant", "")
            if ckey not in stats:
                disp = contestant_display_name(entry, repos)
                stats[ckey] = {
                    "key": ckey,
                    "name": disp,
                    "struct_name": to_pascal_case(disp),
                    "wins": 0,
                    "ranked": 0,
                    "disqualified": 0,
                    "ratios": [],
                    "url": "",
                    "sha": "",
                    "full_sha": "",
                    "commit_date": "",
                    "commit_message": "",
                }
            status = entry.get("status")
            if status == "ranked":
                stats[ckey]["ranked"] += 1
                if entry.get("rank") == 1:
                    stats[ckey]["wins"] += 1
                rel = entry.get("relative", 1.0)
                if rel and rel > 0:
                    stats[ckey]["ratios"].append(rel)
            elif status == "disqualified":
                stats[ckey]["disqualified"] += 1

    rows = list(stats.values())
    for row in rows:
        ratios = row["ratios"]
        row["geo_mean"] = (
            math.exp(sum(math.log(r) for r in ratios) / len(ratios))
            if ratios
            else float("inf")
        )

    rows.sort(
        key=lambda r: (-r["wins"], -r["ranked"], r["geo_mean"], r["name"].lower())
    )
    return rows


def emit_doc_block(prefix: str, lines: list[str]) -> list[str]:
    return [f"{prefix} {ln}" if ln else prefix for ln in lines]


def build_puzzle_table_md(
    puzzle: dict[str, Any], repos: dict[str, dict[str, Any]]
) -> list[str]:
    md = [
        "| # | Contestant | Language | Mean ± σ | Min … Max | Relative | Output |",
        "|---:|---|---|---:|---:|---:|---:|",
    ]
    for e in puzzle.get("entries", []):
        name = contestant_display_name(e, repos)
        struct_name = to_pascal_case(name)
        lang = md_escape(e.get("language", ""))
        status = e.get("status")
        if status == "ranked":
            rank = e.get("rank", 0)
            rel = e.get("relative", 1.0)
            rel_str = "**1.00×**" if rank == 1 else f"{rel:.2f}×"
            mean_std = f"{fmt_time(e['mean'])} ± {fmt_time(e.get('stddev', 0.0))}"
            rng = f"{fmt_time(e['min'])} … {fmt_time(e['max'])}"
            out_raw = e.get("output", "")
            if len(out_raw) > 36:
                out_raw = out_raw[:33] + "..."
            out_cell = f"`{md_escape(out_raw)}`" if out_raw else "—"
            md.append(
                f"| {rank} | [`{name}`](crate::contestants::{struct_name}) | {lang} | {mean_std} | {rng} | {rel_str} | {out_cell} |"
            )
        elif status == "disqualified":
            reason = md_escape(e.get("reason", "disqualified"))
            md.append(
                f"| DQ | ~~[`{name}`](crate::contestants::{struct_name})~~ | {lang} | — | — | *disqualified ({reason})* | — |"
            )
        else:
            reason = md_escape(e.get("reason", "failed"))
            md.append(
                f"| ERR | [`{name}`](crate::contestants::{struct_name}) | {lang} | — | — | *error ({reason})* | — |"
            )
    return md


def generate_lib_rs(state: dict[str, Any]) -> str:
    generated_at = state.get("generated_at", "")
    env = state.get("environment", {})
    repos = state.get("repos", {})
    puzzles = state.get("puzzles", [])
    standings = compute_standings(state)
    toolchains = env.get("toolchains", {})

    by_day: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for p in puzzles:
        by_day[p["day"]].append(p)

    # Crate root module docs
    cpu_str = env.get("cpu", "unknown")
    spec_bits: list[str] = []
    if env.get("cores"):
        spec_bits.append(f"{env['cores']} vCPU")
    if env.get("memory"):
        spec_bits.append(str(env["memory"]))
    cpu_display = f"{cpu_str} ({', '.join(spec_bits)})" if spec_bits else cpu_str

    meta_bits = [f"Updated `{generated_at}`"]
    if env.get("runner"):
        meta_bits.append(md_escape(env["runner"]))
    meta_bits.append(md_escape(cpu_display))
    if env.get("os"):
        meta_bits.append(md_escape(env["os"]))
    meta_bits.append("[`data.json`](../data.json)")

    crate_doc: list[str] = [
        "# Advent of Code 2026",
        "",
        " · ".join(meta_bits),
        "",
        "Automated [Hyperfine](https://github.com/sharkdp/hyperfine) benchmarks, refreshed every 30 minutes on new commits.",
        "",
        "## Overall Standings",
        "",
        "| # | Contestant | Wins | Ranked | DQ | Geo. Mean | Commit |",
        "|---:|---|---:|---:|---:|---:|---|",
    ]

    for idx, row in enumerate(standings, start=1):
        geo = f"{row['geo_mean']:.2f}×" if row["geo_mean"] != float("inf") else "—"
        commit_cell = (
            f"[`{row['sha']}`]({repo_commit_url(row['url'], row['full_sha'])})"
            if row["url"]
            else "—"
        )
        crate_doc.append(
            f"| {idx} | [`{row['name']}`](crate::contestants::{row['struct_name']}) | {row['wins']} | {row['ranked']} | {row['disqualified']} | {geo} | {commit_cell} |"
        )

    crate_doc.extend(
        [
            "",
            "## Puzzles",
            "",
            "| Day | Part | Module | Fastest |",
            "|---:|---:|---|---|",
        ]
    )

    for day in sorted(by_day.keys()):
        for p in sorted(by_day[day], key=lambda x: x["part"]):
            part = p["part"]
            ranked = [e for e in p.get("entries", []) if e.get("status") == "ranked"]
            if ranked:
                top = ranked[0]
                top_name = contestant_display_name(top, repos)
                fastest = f"{top_name} ({md_escape(top.get('language', ''))}) — {fmt_time(top['mean'])}"
            else:
                fastest = "—"
            crate_doc.append(
                f"| {day} | {part} | [`day{day}::part{part}`] | {fastest} |"
            )

    for day in sorted(by_day.keys()):
        for p in sorted(by_day[day], key=lambda x: x["part"]):
            part = p["part"]
            crate_doc.extend(
                [
                    "",
                    f"### Day {day} — Part {part}",
                    "",
                    *build_puzzle_table_md(p, repos),
                ]
            )

    crate_doc.extend(
        [
            "",
            "## Repositories",
            "",
            "| Contestant | Repo | Commit | Date | Message |",
            "|---|---|---|---|---|",
        ]
    )
    for info in repos.values():
        web = repo_web_url(info["url"])
        slug = repo_slug(info["url"])
        c_url = repo_commit_url(info["url"], info.get("full_sha", info["sha"]))
        crate_doc.append(
            f"| [`{info['name']}`](crate::contestants::{to_pascal_case(info['name'])}) | [{slug}]({web}) | [`{info['sha']}`]({c_url}) | {md_escape(info.get('commit_date', ''))} | {md_escape(info.get('commit_message', ''))} |"
        )

    crate_doc.extend(
        [
            "",
            "## Runner & Toolchains",
            "",
            f"See [`runner`] for full hardware metadata and all {len(toolchains)} installed toolchains.",
        ]
    )

    src_lines: list[str] = [
        "#![allow(dead_code, deprecated)]",
        "",
        *emit_doc_block("//!", crate_doc),
        "",
    ]

    # Contestants module
    src_lines.extend(
        emit_doc_block(
            "///",
            ["Contestant profiles, repositories, and per-puzzle standings."],
        )
    )
    src_lines.append("pub mod contestants {")
    for row in standings:
        ckey = row["key"]
        struct_doc = [
            f"Contestant **{md_escape(row['name'])}**.",
            "",
        ]
        if row["url"]:
            struct_doc.extend(
                [
                    f"- **Repository:** [{repo_slug(row['url'])}]({repo_web_url(row['url'])})",
                    f"- **Latest commit:** [`{row['sha']}`]({repo_commit_url(row['url'], row['full_sha'])}) ({md_escape(row['commit_date'])}) — {md_escape(row['commit_message'])}",
                ]
            )
        geo = f"{row['geo_mean']:.2f}×" if row["geo_mean"] != float("inf") else "—"
        struct_doc.extend(
            [
                f"- **1st places:** {row['wins']} · **Ranked:** {row['ranked']} · **Geo. Mean:** {geo}",
                "",
                "| Day | Part | Language | Mean ± σ | Relative | Output |",
                "|---:|---:|---|---:|---:|---:|",
            ]
        )
        for p in puzzles:
            for e in p.get("entries", []):
                if e.get("contestant") != ckey:
                    continue
                lang = md_escape(e.get("language", ""))
                if e.get("status") == "ranked":
                    mean_std = f"{fmt_time(e['mean'])} ± {fmt_time(e.get('stddev', 0.0))}"
                    rel = "**1.00×**" if e.get("rank") == 1 else f"{e.get('relative', 1.0):.2f}×"
                    out_raw = e.get("output", "")
                    if len(out_raw) > 36:
                        out_raw = out_raw[:33] + "..."
                    out_cell = f"`{md_escape(out_raw)}`" if out_raw else "—"
                    struct_doc.append(
                        f"| [`{p['day']}`](crate::day{p['day']}) | [`{p['part']}`](crate::day{p['day']}::part{p['part']}) | {lang} | {mean_std} | {rel} | {out_cell} |"
                    )
                elif e.get("status") == "disqualified":
                    reason = md_escape(e.get("reason", "disqualified"))
                    struct_doc.append(
                        f"| [`{p['day']}`](crate::day{p['day']}) | [`{p['part']}`](crate::day{p['day']}::part{p['part']}) | {lang} | — | *disqualified ({reason})* | — |"
                    )
                else:
                    reason = md_escape(e.get("reason", "failed"))
                    struct_doc.append(
                        f"| [`{p['day']}`](crate::day{p['day']}) | [`{p['part']}`](crate::day{p['day']}::part{p['part']}) | {lang} | — | *error ({reason})* | — |"
                    )

        src_lines.extend(
            [f"    {ln}" for ln in emit_doc_block("///", struct_doc)]
        )
        src_lines.append(f"    pub struct {row['struct_name']};")
        src_lines.append("")
    src_lines.append("}")
    src_lines.append("")

    # Day / Part modules
    for day in sorted(by_day.keys()):
        day_parts = sorted(by_day[day], key=lambda x: x["part"])
        part_links = ", ".join(f"[`day{day}::part{p['part']}`]" for p in day_parts)
        src_lines.extend(
            emit_doc_block(
                "///",
                [f"Advent of Code 2026 — Day {day} ({part_links})."],
            )
        )
        src_lines.append(f"pub mod day{day} {{")
        for p in day_parts:
            part = p["part"]
            part_doc = [
                f"Day {day} — Part {part} Hyperfine benchmark results.",
                "",
                *build_puzzle_table_md(p, repos),
            ]
            src_lines.extend(
                [f"    {ln}" for ln in emit_doc_block("///", part_doc)]
            )
            src_lines.append(f"    pub mod part{part} {{")

            used_consts: set[str] = set()
            for e in p.get("entries", []):
                name = contestant_display_name(e, repos)
                cname = to_upper_snake(name)
                if cname in used_consts:
                    cname = to_upper_snake(f"{name}_{e.get('language', 'ALT')}")
                used_consts.add(cname)

                lang = md_escape(e.get("language", ""))
                status = e.get("status")
                if status == "ranked":
                    mean_std = f"{fmt_time(e['mean'])} ± {fmt_time(e.get('stddev', 0.0))}"
                    rng = f"{fmt_time(e['min'])} … {fmt_time(e['max'])}"
                    rel = "1.00× (fastest)" if e.get("rank") == 1 else f"{e.get('relative', 1.0):.2f}×"
                    cdoc = [
                        f"Rank #{e.get('rank')} — **{md_escape(name)}** ({lang}).",
                        "",
                        f"- **Mean ± σ:** {mean_std}",
                        f"- **Range:** {rng} ({e.get('runs', 0)} runs)",
                        f"- **Relative:** {rel}",
                        f"- **Verified output:** `{md_escape(e.get('output', ''))}`",
                    ]
                    src_lines.extend(
                        [f"        {ln}" for ln in emit_doc_block("///", cdoc)]
                    )
                    src_lines.append(
                        f"        pub const {cname}: &str = {rust_str(mean_std)};"
                    )
                elif status == "disqualified":
                    reason = e.get("reason", "disqualified")
                    cdoc = [
                        f"**{md_escape(name)}** ({lang}) — disqualified ({md_escape(reason)}).",
                    ]
                    src_lines.extend(
                        [f"        {ln}" for ln in emit_doc_block("///", cdoc)]
                    )
                    src_lines.append(
                        f"        #[deprecated(note = {rust_str(f'Disqualified: {reason}')})]"
                    )
                    src_lines.append(
                        f"        pub const {cname}: &str = {rust_str(f'Disqualified ({reason})')};"
                    )
                else:
                    reason = e.get("reason", "failed")
                    cdoc = [
                        f"**{md_escape(name)}** ({lang}) — error ({md_escape(reason)}).",
                    ]
                    src_lines.extend(
                        [f"        {ln}" for ln in emit_doc_block("///", cdoc)]
                    )
                    src_lines.append(
                        f"        #[deprecated(note = {rust_str(f'Error: {reason}')})]"
                    )
                    src_lines.append(
                        f"        pub const {cname}: &str = {rust_str(f'Error ({reason})')};"
                    )
                src_lines.append("")
            src_lines.append("    }")
            src_lines.append("")
        src_lines.append("}")
        src_lines.append("")

    # Runner module
    runner_doc = [
        "Benchmark runner hardware, OS, and installed toolchain versions.",
        "",
        "| Tool | Version |",
        "|---|---|",
    ]
    for k, v in toolchains.items():
        runner_doc.append(f"| `{md_escape(k)}` | {md_escape(v)} |")

    src_lines.extend(emit_doc_block("///", runner_doc))
    src_lines.append("pub mod runner {")
    runner_consts = [
        ("GENERATED_AT", "&str", rust_str(generated_at), "UTC ISO-8601 timestamp of last benchmark run."),
        ("RUNNER", "&str", rust_str(env.get("runner", "unknown")), "Execution environment name."),
        ("OS", "&str", rust_str(env.get("os", "unknown")), "Operating system distribution."),
        ("KERNEL", "&str", rust_str(env.get("kernel", "unknown")), "Linux kernel release."),
        ("CPU", "&str", rust_str(cpu_str), "CPU model string from `/proc/cpuinfo`."),
        ("CORES", "u32", str(int(env.get("cores") or 0)), "Logical CPU count."),
        ("MEMORY", "&str", rust_str(env.get("memory", "unknown")), "Total system memory."),
    ]
    for cname, ctype, cval, cdesc in runner_consts:
        src_lines.append(f"    /// {cdesc}")
        src_lines.append(f"    pub const {cname}: {ctype} = {cval};")
    src_lines.append("}")
    src_lines.append("")

    return "\n".join(src_lines)


def write_redirect_index(dist_dir: Path) -> None:
    redirect_html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta http-equiv="refresh" content="0; url=aoc_2026/index.html" />
  <title>aoc_2026 — Rustdoc</title>
</head>
<body>
  <p>Redirecting to <a href="aoc_2026/index.html">aoc_2026/index.html</a>...</p>
</body>
</html>
"""
    (dist_dir / "index.html").write_text(redirect_html, encoding="utf-8")


def main() -> int:
    if shutil.which("rustdoc") is None:
        if os.name == "nt":
            wsl_script = to_wsl_path(Path(__file__))
            proc = subprocess.run(["wsl", "-d", "Debian", "--", "python3", wsl_script])
            return proc.returncode
        raise RuntimeError("`rustdoc` was not found on PATH.")

    if not STATE_PATH.exists():
        raise FileNotFoundError(f"Missing {STATE_PATH}. Run scripts/bench.py first.")

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        lib_rs = Path(tmpdir) / "lib.rs"
        lib_rs.write_text(generate_lib_rs(state), encoding="utf-8")

        subprocess.run(
            [
                "rustdoc",
                "--crate-name",
                "aoc_2026",
                "--edition",
                "2024",
                "--crate-type",
                "lib",
                "-D",
                "rustdoc::broken_intra_doc_links",
                "--out-dir",
                str(DIST_DIR),
                str(lib_rs),
            ],
            check=True,
        )

    write_redirect_index(DIST_DIR)
    (DIST_DIR / "data.json").write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(f"[site] Built real rustdoc leaderboard in {DIST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
