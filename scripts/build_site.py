#!/usr/bin/env python3
"""Generate the AoC 2026 benchmark leaderboard using standalone `rustdoc` Markdown mode."""

from __future__ import annotations

import html
import json
import math
import os
import re
import shutil
import subprocess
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


def md_escape(value: Any) -> str:
    """Escape text for safe inclusion inside Markdown table cells."""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    text = text.replace("\\", "\\\\")
    text = text.replace("|", "\\|")
    text = text.replace("[", "\\[").replace("]", "\\]")
    text = text.replace("`", "'")
    return text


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
            "wins": 0,
            "ranked": 0,
            "disqualified": 0,
            "ratios": [],
            "url": info["url"],
            "sha": info["sha"],
            "full_sha": info.get("full_sha", info["sha"]),
        }

    for puzzle in puzzles:
        for entry in puzzle.get("entries", []):
            ckey = entry.get("contestant", "")
            if ckey not in stats:
                stats[ckey] = {
                    "key": ckey,
                    "name": contestant_display_name(entry, repos),
                    "wins": 0,
                    "ranked": 0,
                    "disqualified": 0,
                    "ratios": [],
                    "url": "",
                    "sha": "",
                    "full_sha": "",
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


def lang_icon_html(language: str) -> str:
    """Return a single-line inline 16x16 SVG icon + label for Markdown table cells."""
    low = language.lower()
    if "rust" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="#e46c36" stroke-width="2" stroke-dasharray="2.5 1.3"/><circle cx="8" cy="8" r="2.3" fill="#e46c36"/></svg>'
    elif "holyphp" in low or "hphp" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><ellipse cx="8" cy="3.2" rx="4.5" ry="1.3" fill="none" stroke="#e0af38" stroke-width="1.3"/><rect x="2" y="5.5" width="12" height="7.5" rx="3.5" fill="#7c5cbf"/><path d="M5.2 7.5v3.5M10.8 7.5v3.5M5.2 9.2h5.6" stroke="#fff" stroke-width="1.3" stroke-linecap="round"/></svg>'
    elif "holyc" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="#d4941d"/><path d="M8 4v8M5.2 6.5h5.6" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/></svg>'
    elif "php" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><ellipse cx="8" cy="8" rx="7" ry="4.6" fill="#617fbe"/><path d="M4.5 9.8V6.2h1.6c.7 0 1.1.4 1.1 1s-.4 1-1.1 1H4.5M8.2 9.8V6.2h1.6c.7 0 1.1.4 1.1 1s-.4 1-1.1 1H8.2" fill="none" stroke="#fff" stroke-width="1.2" stroke-linecap="round"/></svg>'
    elif "go" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="1.5" y="4" width="13" height="8" rx="4" fill="#00add8"/><circle cx="5.5" cy="8" r="1.4" fill="#fff"/><circle cx="10.5" cy="8" r="1.4" fill="#fff"/><circle cx="5.7" cy="8" r="0.6" fill="#1c2028"/><circle cx="10.7" cy="8" r="0.6" fill="#1c2028"/></svg>'
    elif "lua" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5.5" fill="#2c52a0"/><circle cx="9.8" cy="6.2" r="1.4" fill="#fff"/><circle cx="13.2" cy="2.8" r="1.5" fill="#2c52a0"/></svg>'
    elif "python" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M8 2c-2.5 0-2.3 1.1-2.3 1.1V4.5H8v.6H4.2S2.5 4.9 2.5 7.4s1.5 2.4 1.5 2.4h1V8.4s-.1-1.4 1.4-1.4h2.5s1.3 0 1.3-1.3V3.2S10.4 2 8 2z" fill="#3776ab"/><path d="M8 14c2.5 0 2.3-1.1 2.3-1.1v-1.4H8v-.6h3.8s1.7.2 1.7-2.3-1.5-2.4-1.5-2.4h-1v1.4s.1 1.4-1.4 1.4H7.1s-1.3 0-1.3 1.3v2.5S5.6 14 8 14z" fill="#e5b832"/></svg>'
    elif "ruby" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="4.5,3 11.5,3 14,6.5 8,13.5 2,6.5" fill="#cc342d"/><polyline points="2,6.5 14,6.5 8,13.5 5.5,6.5 8,3 10.5,6.5" fill="none" stroke="#f6a8a5" stroke-width="0.9"/></svg>'
    elif "lolcat" in low or "lolcode" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="3,7.5 3.5,2.5 6.5,5 9.5,5 12.5,2.5 13,7.5 11.5,13 4.5,13" fill="#14b8a6"/><circle cx="6.2" cy="8.5" r="0.9" fill="#fff"/><circle cx="9.8" cy="8.5" r="0.9" fill="#fff"/></svg>'
    elif "c++" in low or "cpp" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="8,1.5 14,4.8 14,11.2 8,14.5 2,11.2 2,4.8" fill="#3a7bd5"/><path d="M9.5 6.2a2.5 2.5 0 1 0 0 3.6M10.5 8h2.2M11.6 6.9v2.2" fill="none" stroke="#fff" stroke-width="1.3" stroke-linecap="round"/></svg>'
    elif "c#" in low or "csharp" in low or ".net" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="8,1.5 14,4.8 14,11.2 8,14.5 2,11.2 2,4.8" fill="#2e8b57"/><path d="M8.5 6.2a2.4 2.4 0 1 0 0 3.6M10 6.5v3M11.8 6.5v3M9.3 7.4h3.2M9.3 8.8h3.2" fill="none" stroke="#fff" stroke-width="1.1" stroke-linecap="round"/></svg>'
    elif low.strip() == "c" or low.startswith("c "):
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="8,1.5 14,4.8 14,11.2 8,14.5 2,11.2 2,4.8" fill="#4a79b8"/><path d="M10.2 6.1a2.7 2.7 0 1 0 0 3.8" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/></svg>'
    elif "typescript" in low or low.strip() == "ts":
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="2" y="2" width="12" height="12" rx="2.2" fill="#3178c6"/><path d="M4.2 7h4M6.2 7v5M9.5 11.4c.4.4 1 .6 1.6.6.8 0 1.4-.4 1.4-1.1 0-1.4-2.8-.8-2.8-2.3 0-.7.6-1.2 1.5-1.2.6 0 1 .2 1.3.5" fill="none" stroke="#fff" stroke-width="1.2" stroke-linecap="round"/></svg>'
    elif "javascript" in low or low.strip() == "js":
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="2" y="2" width="12" height="12" rx="2.2" fill="#e5b832"/><path d="M7.2 7v3.6c0 .8-.5 1.3-1.3 1.3-.5 0-.9-.2-1.2-.5M9.4 11.4c.4.4 1 .6 1.6.6.8 0 1.4-.4 1.4-1.1 0-1.4-2.7-.8-2.7-2.3 0-.7.6-1.2 1.4-1.2.6 0 1 .2 1.3.5" fill="none" stroke="#1c2028" stroke-width="1.2" stroke-linecap="round"/></svg>'
    elif "lisp" in low or "sbcl" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="#7d4aa6"/><path d="M5.5 4.2l5 7.6M8 8l-2.5 3.8" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/></svg>'
    elif "elixir" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M8.5 2C6 4.8 4.2 7.5 4.2 10.2a3.8 3.8 0 0 0 7.6 0c0-2.5-1.8-4.5-3.3-8.2z" fill="#7e57c2"/></svg>'
    elif "crystal" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="8,1.5 14,8 8,14.5 2,8" fill="#7c8798"/><polygon points="8,1.5 14,8 8,8" fill="#a5b1c2"/></svg>'
    elif "zig" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="2" y="2" width="12" height="12" rx="2" fill="#e68a00"/><path d="M4.5 5.2h6.8L4.7 10.8h6.8" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    elif "kotlin" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><polygon points="2.5,2.5 13.5,2.5 8,8 13.5,13.5 2.5,13.5" fill="#7f52ff"/><polygon points="2.5,2.5 8.5,2.5 2.5,8.5" fill="#e44857"/></svg>'
    elif "asm" in low or "nasm" in low:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="4" y="4" width="8" height="8" rx="1.2" fill="#64748b"/><path d="M6 2v2M10 2v2M6 12v2M10 12v2M2 6h2M2 10h2M12 6h2M12 10h2" stroke="#64748b" stroke-width="1.3" stroke-linecap="round"/></svg>'
    else:
        svg = '<svg class="lang-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="#7b8794"/></svg>'

    return f'<span class="lang-chip">{svg}<span>{html.escape(language)}</span></span>'


def build_puzzle_table_md(
    puzzle: dict[str, Any], repos: dict[str, dict[str, Any]]
) -> list[str]:
    md = [
        "| # | Contestant | Language | Mean ± σ | Min … Max | Relative | Output |",
        "|---:|---|---|---:|---:|---:|---:|",
    ]
    for e in puzzle.get("entries", []):
        name = html.escape(contestant_display_name(e, repos))
        lang_raw = e.get("language", "")
        lang_cell = lang_icon_html(lang_raw) if lang_raw else "—"
        status = e.get("status")
        if status == "ranked":
            rank = e.get("rank", 0)
            rank_cell = (
                f'<span class="rank-{rank}">#{rank}</span>'
                if rank in (1, 2, 3)
                else str(rank)
            )
            rel = e.get("relative", 1.0)
            rel_str = (
                '<span class="fastest-pill">1.00×</span>'
                if rank == 1
                else f"{rel:.2f}×"
            )
            mean_std = f"{fmt_time(e['mean'])} ± {fmt_time(e.get('stddev', 0.0))}"
            rng = f"{fmt_time(e['min'])} … {fmt_time(e['max'])}"
            out_raw = e.get("output", "")
            if len(out_raw) > 36:
                out_raw = out_raw[:33] + "..."
            out_cell = f"`{md_escape(out_raw)}`" if out_raw else "—"
            md.append(
                f"| {rank_cell} | **{name}** | {lang_cell} | {mean_std} | {rng} | {rel_str} | {out_cell} |"
            )
        elif status == "disqualified":
            reason = md_escape(e.get("reason", "disqualified"))
            md.append(
                f'| <span class="dq-note">DQ</span> | ~~{name}~~ | {lang_cell} | — | — | <span class="dq-note">disqualified ({reason})</span> | — |'
            )
        else:
            reason = md_escape(e.get("reason", "failed"))
            md.append(
                f'| <span class="dq-note">ERR</span> | {name} | {lang_cell} | — | — | <span class="dq-note">error ({reason})</span> | — |'
            )
    return md


def generate_markdown(state: dict[str, Any]) -> str:
    generated_at = state.get("generated_at", "")
    env = state.get("environment", {})
    repos = state.get("repos", {})
    puzzles = state.get("puzzles", [])
    standings = compute_standings(state)
    toolchains = env.get("toolchains", {})

    by_day: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for p in puzzles:
        by_day[p["day"]].append(p)

    cpu_str = env.get("cpu", "unknown")
    spec_bits: list[str] = []
    if env.get("cores"):
        spec_bits.append(f"{env['cores']} vCPU")
    if env.get("memory"):
        spec_bits.append(str(env["memory"]))
    cpu_display = f"{cpu_str} ({', '.join(spec_bits)})" if spec_bits else cpu_str

    meta_parts = [
        f'Updated <span id="generated-at" class="mono" data-iso="{html.escape(generated_at, quote=True)}">{html.escape(generated_at)}</span>'
    ]
    if env.get("runner"):
        meta_parts.append(html.escape(env["runner"]))
    meta_parts.append(html.escape(cpu_display))
    if env.get("os"):
        meta_parts.append(html.escape(env["os"]))
    meta_parts.append('<a href="data.json" class="mono">data.json</a>')

    lines: list[str] = [
        "% Advent of Code 2026 — Benchmarks",
        "",
        f'<p class="meta-line">{" · ".join(meta_parts)}</p>',
        "",
        "# Standings",
        "",
        "| # | Contestant | Wins | Ranked | DQ | Geo. Mean | Commit |",
        "|---:|---|---:|---:|---:|---:|---|",
    ]

    for idx, row in enumerate(standings, start=1):
        rank_cell = (
            f'<span class="rank-{idx}">#{idx}</span>'
            if idx in (1, 2, 3)
            else str(idx)
        )
        geo = f"{row['geo_mean']:.2f}×" if row["geo_mean"] != float("inf") else "—"
        commit_cell = (
            f"[`{row['sha']}`]({repo_commit_url(row['url'], row['full_sha'])})"
            if row["url"]
            else "—"
        )
        lines.append(
            f"| {rank_cell} | **{md_escape(row['name'])}** | {row['wins']} | {row['ranked']} | {row['disqualified']} | {geo} | {commit_cell} |"
        )

    for day in sorted(by_day.keys()):
        lines.extend(["", f"# Day {day}"])
        for p in sorted(by_day[day], key=lambda x: x["part"]):
            part = p["part"]
            lines.extend(
                [
                    "",
                    f"## Part {part}",
                    "",
                    *build_puzzle_table_md(p, repos),
                ]
            )

    lines.extend(
        [
            "",
            "# Repositories",
            "",
            "| Contestant | Repo | Commit | Date | Message |",
            "|---|---|---|---|---|",
        ]
    )
    for info in repos.values():
        web = repo_web_url(info["url"])
        slug = repo_slug(info["url"])
        c_url = repo_commit_url(info["url"], info.get("full_sha", info["sha"]))
        lines.append(
            f"| **{md_escape(info['name'])}** | [{slug}]({web}) | [`{info['sha']}`]({c_url}) | {md_escape(info.get('commit_date', ''))} | {md_escape(info.get('commit_message', ''))} |"
        )

    env_rows: list[str] = []
    for field in ("runner", "os", "kernel", "cpu", "cores", "memory"):
        val = env.get(field)
        if val is not None and val != "":
            disp = f"{val} vCPU" if field == "cores" else str(val)
            env_rows.append(
                f'<tr><td><code>{html.escape(field)}</code></td><td><code>{html.escape(disp)}</code></td></tr>'
            )
    for k, v in toolchains.items():
        env_rows.append(
            f'<tr><td><code>{html.escape(k)}</code></td><td><code>{html.escape(v)}</code></td></tr>'
        )

    lines.extend(
        [
            "",
            "# Runner & Toolchains",
            "",
            f'<details><summary>Runner environment &amp; installed toolchains ({len(toolchains)})</summary>',
            f'<table><thead><tr><th>Tool</th><th>Version</th></tr></thead><tbody>{"".join(env_rows)}</tbody></table>',
            "</details>",
        ]
    )

    return "\n".join(lines) + "\n"


def render_style_css() -> str:
    return """/* Softened rustdoc standalone Markdown stylesheet (Light, Dark, Ayu) */
:root,
html[data-theme="light"] {
  --bg: #f8f9fb;
  --fg: #2c3440;
  --heading: #1f2630;
  --muted: #667385;
  --sidebar-bg: #f0f2f6;
  --sidebar-hover: #e5e9f0;
  --border: #e2e6ee;
  --link: #2f6db0;
  --code-bg: #edf1f6;
  --row-hover: #f2f4f8;
  --fastest-fg: #1b7a52;
  --fastest-bg: rgba(27, 122, 82, 0.10);
  --rank-gold: #b87c14;
  --rank-silver: #6d7988;
  --rank-bronze: #a36238;
  --dq-fg: #8b6870;
}

html[data-theme="dark"] {
  --bg: #1b1f27;
  --fg: #cdd4df;
  --heading: #e1e6ee;
  --muted: #8793a5;
  --sidebar-bg: #151920;
  --sidebar-hover: #1f2531;
  --border: #2a313e;
  --link: #7ab0f5;
  --code-bg: #232935;
  --row-hover: #202530;
  --fastest-fg: #66d19e;
  --fastest-bg: rgba(102, 209, 158, 0.13);
  --rank-gold: #e3b341;
  --rank-silver: #9aa5b4;
  --rank-bronze: #d08c5c;
  --dq-fg: #9e7d85;
}

html[data-theme="ayu"] {
  --bg: #131820;
  --fg: #c2cad4;
  --heading: #dce3ec;
  --muted: #788496;
  --sidebar-bg: #0f141b;
  --sidebar-hover: #1a212c;
  --border: #242d39;
  --link: #59b6d9;
  --code-bg: #19202b;
  --row-hover: #171d27;
  --fastest-fg: #7fd69a;
  --fastest-bg: rgba(127, 214, 154, 0.13);
  --rank-gold: #e6b450;
  --rank-silver: #98a4b5;
  --rank-bronze: #d48c5e;
  --dq-fg: #9a7c86;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  font-size: 15.5px;
  scroll-behavior: smooth;
  scroll-padding-top: 20px;
}

body.rustdoc {
  margin: 0;
  padding: 36px 48px 56px;
  background: var(--bg);
  color: var(--fg);
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  line-height: 1.62;
  -webkit-font-smoothing: antialiased;
}

code,
pre,
.mono {
  font-family: "JetBrains Mono", "Source Code Pro", ui-monospace, SFMono-Regular, Menlo, monospace;
}

code {
  background: var(--code-bg);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 0.85em;
}

a {
  color: var(--link);
  text-decoration: none;
}

a:hover {
  text-decoration: underline;
}

h1.title {
  margin: 0 0 6px;
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--heading);
  letter-spacing: -0.02em;
}

.meta-line {
  margin: 0 0 26px;
  color: var(--muted);
  font-size: 0.88rem;
}

h1:not(.title) {
  margin: 34px 0 12px;
  padding-bottom: 6px;
  font-size: 1.28rem;
  font-weight: 600;
  color: var(--heading);
  border-bottom: 1px solid var(--border);
}

h2 {
  margin: 22px 0 10px;
  font-size: 1.03rem;
  font-weight: 600;
  color: var(--muted);
}

.doc-anchor {
  color: var(--muted);
  opacity: 0.45;
  margin-right: 7px;
  font-weight: 400;
  text-decoration: none;
}

h1:hover .doc-anchor,
h2:hover .doc-anchor {
  opacity: 0.9;
  color: var(--link);
}

/* rustdoc standalone TOC (<nav id="rustdoc">) */
nav#rustdoc {
  background: var(--sidebar-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 14px 16px;
  margin: 0 0 26px;
  font-size: 0.88rem;
}

nav#rustdoc ul {
  list-style: none;
  margin: 0;
  padding: 0;
}

nav#rustdoc > ul > li {
  margin: 4px 0;
}

nav#rustdoc > ul > li > a {
  font-weight: 500;
  color: var(--fg);
}

nav#rustdoc > ul > li > ul {
  padding-left: 14px;
  margin: 3px 0 6px;
}

nav#rustdoc > ul > li > ul > li {
  margin: 2px 0;
}

nav#rustdoc a {
  display: inline-block;
  padding: 2px 4px;
  border-radius: 3px;
}

nav#rustdoc a:hover {
  background: var(--sidebar-hover);
  text-decoration: none;
}

@media (min-width: 960px) {
  nav#rustdoc {
    position: fixed;
    top: 0;
    left: 0;
    width: 240px;
    height: 100vh;
    overflow-y: auto;
    border-radius: 0;
    border: 0;
    border-right: 1px solid var(--border);
    margin: 0;
    padding: 28px 18px;
  }

  body.rustdoc {
    margin-left: 240px;
    max-width: 960px;
  }
}

@media (max-width: 640px) {
  body.rustdoc {
    padding: 20px 16px 40px;
  }
}

/* Tables */
body.rustdoc div:has(> table) {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0 18px;
  font-size: 0.9rem;
}

th,
td {
  padding: 9px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}

thead th {
  background: var(--row-hover);
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

tbody tr:hover {
  background: var(--row-hover);
}

td:nth-child(n+4) {
  font-variant-numeric: tabular-nums;
}

/* Language icons & subtle accents */
.lang-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-weight: 500;
  white-space: nowrap;
}

.lang-icon {
  flex-shrink: 0;
  display: inline-block;
  vertical-align: middle;
}

.rank-1 { color: var(--rank-gold); font-weight: 700; }
.rank-2 { color: var(--rank-silver); font-weight: 600; }
.rank-3 { color: var(--rank-bronze); font-weight: 600; }

.fastest-pill {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--fastest-bg);
  color: var(--fastest-fg);
  font-weight: 600;
  font-size: 0.86em;
}

.dq-note {
  color: var(--dq-fg);
  font-style: italic;
}

details {
  margin-top: 10px;
}

details summary {
  cursor: pointer;
  font-weight: 500;
  color: var(--fg);
  padding: 6px 0;
}

/* Footer & theme switcher */
.doc-footer {
  margin-top: 42px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  font-size: 0.84rem;
  color: var(--muted);
}

.theme-switch {
  display: flex;
  align-items: center;
  gap: 8px;
}

.theme-btn {
  background: none;
  border: 0;
  padding: 0;
  font: inherit;
  color: var(--muted);
  cursor: pointer;
}

.theme-btn:hover,
.theme-btn.active {
  color: var(--heading);
  text-decoration: underline;
}
"""


def render_header_html() -> str:
    return """<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
<script>
(function(){
  try {
    var t = localStorage.getItem("aoc2026_theme");
    if (!t && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) t = "dark";
    if (t === "light" || t === "dark" || t === "ayu") document.documentElement.setAttribute("data-theme", t);
  } catch (_) {}
})();
</script>
"""


def render_footer_html() -> str:
    return """<footer class="doc-footer">
  <span>Rendered with <code>rustdoc</code> &middot; Updated every 30 min on new commits &middot; <a href="data.json" class="mono">data.json</a></span>
  <span class="theme-switch" aria-label="Theme">
    <button type="button" class="theme-btn" data-theme="light">light</button>
    &middot;
    <button type="button" class="theme-btn" data-theme="dark">dark</button>
    &middot;
    <button type="button" class="theme-btn" data-theme="ayu">ayu</button>
  </span>
</footer>
<script>
(function () {
  var KEY = "aoc2026_theme";
  var root = document.documentElement;
  var buttons = document.querySelectorAll(".theme-btn");

  function setTheme(theme) {
    if (theme !== "light" && theme !== "dark" && theme !== "ayu") theme = "light";
    root.setAttribute("data-theme", theme);
    buttons.forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-theme") === theme);
    });
    try { localStorage.setItem(KEY, theme); } catch (_) {}
  }

  var initial = root.getAttribute("data-theme") || "light";
  setTheme(initial);

  buttons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      setTheme(btn.getAttribute("data-theme"));
    });
  });

  var ts = document.getElementById("generated-at");
  if (ts) {
    var iso = ts.getAttribute("data-iso");
    var d = iso ? new Date(iso) : null;
    if (d && !isNaN(d.getTime())) {
      ts.textContent = d.toLocaleString();
      ts.title = iso;
    }
  }
})();
</script>
"""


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

    (DIST_DIR / "style.css").write_text(render_style_css(), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        index_md = tmp / "index.md"
        header_html = tmp / "header.html"
        footer_html = tmp / "footer.html"

        index_md.write_text(generate_markdown(state), encoding="utf-8")
        header_html.write_text(render_header_html(), encoding="utf-8")
        footer_html.write_text(render_footer_html(), encoding="utf-8")

        subprocess.run(
            [
                "rustdoc",
                "--markdown-css",
                "style.css",
                "--html-in-header",
                str(header_html),
                "--html-after-content",
                str(footer_html),
                "-o",
                str(DIST_DIR),
                str(index_md),
            ],
            check=True,
        )

    (DIST_DIR / "data.json").write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(f"[site] Built standalone rustdoc Markdown leaderboard in {DIST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
