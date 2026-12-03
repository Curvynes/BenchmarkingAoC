#!/usr/bin/env python3
"""Generate the AoC 2026 benchmark leaderboard using the real `rustdoc` tool."""

from __future__ import annotations

import html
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


def render_header_html() -> str:
    return """<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
<style>
  /* Softened contrast & modern typography overrides for official rustdoc */
  html:root,
  html:root[data-theme="light"] {
    --main-background-color: #f8f9fb;
    --main-color: #2c3440;
    --sidebar-background-color: #f0f2f6;
    --sidebar-background-color-hover: #e5e9f0;
    --code-block-background-color: #eff2f6;
    --table-alt-row-background-color: #f2f4f8;
    --headings-border-bottom-color: #e2e6ee;
    --border-color: #e2e6ee;
    --link-color: #2f6db0;
    --sidebar-link-color: #2f6db0;
    --mod-link-color: #2f6db0;
    --type-link-color: #1f7a5c;
    --assoc-item-link-color: #8c5a14;
    --right-side-color: #6b7687;
    --toggles-color: #6b7687;
    --accent-fastest-fg: #1b7a52;
    --accent-fastest-bg: rgba(27, 122, 82, 0.10);
    --rank-gold: #b87c14;
    --rank-silver: #6d7988;
    --rank-bronze: #a36238;
    --dq-color: #8b6870;
  }

  html:root[data-theme="dark"] {
    --main-background-color: #1c2028;
    --main-color: #cbd2dc;
    --sidebar-background-color: #161a21;
    --sidebar-background-color-hover: #212733;
    --code-block-background-color: #232833;
    --table-alt-row-background-color: #20252f;
    --headings-border-bottom-color: #2c3340;
    --border-color: #2c3340;
    --button-background-color: #252b36;
    --link-color: #7ab0f5;
    --sidebar-link-color: #7ab0f5;
    --mod-link-color: #7ab0f5;
    --type-link-color: #64c4a2;
    --assoc-item-link-color: #e2b05e;
    --right-side-color: #8590a2;
    --toggles-color: #8590a2;
    --accent-fastest-fg: #66d19e;
    --accent-fastest-bg: rgba(102, 209, 158, 0.13);
    --rank-gold: #e3b341;
    --rank-silver: #9aa5b4;
    --rank-bronze: #d08c5c;
    --dq-color: #9e7d85;
  }

  html:root[data-theme="ayu"] {
    --main-background-color: #131820;
    --main-color: #c2cad4;
    --sidebar-background-color: #10141b;
    --sidebar-background-color-hover: #1a212c;
    --code-block-background-color: #19202b;
    --table-alt-row-background-color: #171d27;
    --headings-border-bottom-color: #252e3a;
    --border-color: #252e3a;
    --button-background-color: #19202b;
    --link-color: #59b6d9;
    --sidebar-link-color: #59b6d9;
    --mod-link-color: #59b6d9;
    --type-link-color: #67c9a6;
    --assoc-item-link-color: #e6b450;
    --right-side-color: #788496;
    --toggles-color: #788496;
    --accent-fastest-fg: #7fd69a;
    --accent-fastest-bg: rgba(127, 214, 154, 0.13);
    --rank-gold: #e6b450;
    --rank-silver: #98a4b5;
    --rank-bronze: #d48c5e;
    --dq-color: #9a7c86;
  }

  html:root[data-theme="ayu"] h1,
  html:root[data-theme="ayu"] h2,
  html:root[data-theme="ayu"] h3,
  html:root[data-theme="ayu"] h4 {
    color: #dce3ec;
  }

  body,
  p,
  li,
  td,
  th,
  .docblock,
  #crate-search,
  h1, h2, h3, h4, h5, h6,
  .sidebar,
  .mobile-topbar,
  .search-input,
  .search-results .result-name,
  .item-name > a,
  .out-of-band,
  .sub-heading,
  span.since,
  a.src,
  rustdoc-toolbar,
  summary.hideme,
  .rustdoc-breadcrumbs,
  ul.all-items {
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }

  body {
    font-size: 0.96rem;
    line-height: 1.62;
    -webkit-font-smoothing: antialiased;
  }

  code,
  pre,
  .mono,
  .code-header,
  .item-decl {
    font-family: "JetBrains Mono", "Source Code Pro", ui-monospace, SFMono-Regular, Menlo, monospace;
  }

  /* Clean tables with soft borders */
  .docblock table {
    border-collapse: collapse;
    width: 100%;
    margin: 0.9rem 0 1.4rem;
    font-size: 0.9rem;
    border: 0;
  }

  .docblock table th,
  .docblock table td {
    border: 0;
    border-bottom: 1px solid var(--border-color);
    padding: 9px 12px;
    vertical-align: middle;
  }

  .docblock table thead th {
    background: var(--table-alt-row-background-color);
    color: var(--right-side-color);
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    border-top: 1px solid var(--border-color);
  }

  .docblock table tbody tr:nth-child(even) {
    background: transparent;
  }

  .docblock table tbody tr:hover {
    background: var(--table-alt-row-background-color);
  }

  .docblock td code {
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 0.85em;
  }

  .docblock table td:nth-child(n+4) {
    font-variant-numeric: tabular-nums;
  }

  /* Language chips & icons */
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

  /* Subtle rank & fastest accents */
  .rank-1 { color: var(--rank-gold); font-weight: 700; }
  .rank-2 { color: var(--rank-silver); font-weight: 600; }
  .rank-3 { color: var(--rank-bronze); font-weight: 600; }

  .fastest-pill {
    display: inline-block;
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--accent-fastest-bg);
    color: var(--accent-fastest-fg);
    font-weight: 600;
    font-size: 0.86em;
  }

  .dq-note {
    color: var(--dq-color);
    font-style: italic;
  }
</style>
"""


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
                f"| {rank_cell} | [`{name}`](crate::contestants::{struct_name}) | {lang_cell} | {mean_std} | {rng} | {rel_str} | {out_cell} |"
            )
        elif status == "disqualified":
            reason = md_escape(e.get("reason", "disqualified"))
            md.append(
                f'| <span class="dq-note">DQ</span> | ~~[`{name}`](crate::contestants::{struct_name})~~ | {lang_cell} | — | — | <span class="dq-note">disqualified ({reason})</span> | — |'
            )
        else:
            reason = md_escape(e.get("reason", "failed"))
            md.append(
                f'| <span class="dq-note">ERR</span> | [`{name}`](crate::contestants::{struct_name}) | {lang_cell} | — | — | <span class="dq-note">error ({reason})</span> | — |'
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
                top_lang = top.get("language", "")
                lang_chip = lang_icon_html(top_lang) if top_lang else ""
                fastest = f"{top_name} ({lang_chip}) — {fmt_time(top['mean'])}" if lang_chip else f"{top_name} — {fmt_time(top['mean'])}"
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
                lang_raw = e.get("language", "")
                lang_cell = lang_icon_html(lang_raw) if lang_raw else "—"
                if e.get("status") == "ranked":
                    mean_std = f"{fmt_time(e['mean'])} ± {fmt_time(e.get('stddev', 0.0))}"
                    rel = (
                        '<span class="fastest-pill">1.00×</span>'
                        if e.get("rank") == 1
                        else f"{e.get('relative', 1.0):.2f}×"
                    )
                    out_raw = e.get("output", "")
                    if len(out_raw) > 36:
                        out_raw = out_raw[:33] + "..."
                    out_cell = f"`{md_escape(out_raw)}`" if out_raw else "—"
                    struct_doc.append(
                        f"| [`{p['day']}`](crate::day{p['day']}) | [`{p['part']}`](crate::day{p['day']}::part{p['part']}) | {lang_cell} | {mean_std} | {rel} | {out_cell} |"
                    )
                elif e.get("status") == "disqualified":
                    reason = md_escape(e.get("reason", "disqualified"))
                    struct_doc.append(
                        f'| [`{p["day"]}`](crate::day{p["day"]}) | [`{p["part"]}`](crate::day{p["day"]}::part{p["part"]}) | {lang_cell} | — | <span class="dq-note">disqualified ({reason})</span> | — |'
                    )
                else:
                    reason = md_escape(e.get("reason", "failed"))
                    struct_doc.append(
                        f'| [`{p["day"]}`](crate::day{p["day"]}) | [`{p["part"]}`](crate::day{p["day"]}::part{p["part"]}) | {lang_cell} | — | <span class="dq-note">error ({reason})</span> | — |'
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
        header_html = Path(tmpdir) / "header.html"
        lib_rs.write_text(generate_lib_rs(state), encoding="utf-8")
        header_html.write_text(render_header_html(), encoding="utf-8")

        subprocess.run(
            [
                "rustdoc",
                "--crate-name",
                "aoc_2026",
                "--edition",
                "2024",
                "--crate-type",
                "lib",
                "--html-in-header",
                str(header_html),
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
