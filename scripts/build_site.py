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
HALL_OF_SHAME_THRESHOLD = 25.0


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
        best_per_contestant: dict[str, dict[str, Any]] = {}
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
                prev = best_per_contestant.get(ckey)
                if prev is None or entry.get("mean", float("inf")) < prev.get("mean", float("inf")):
                    best_per_contestant[ckey] = entry
            elif status == "disqualified":
                stats[ckey]["disqualified"] += 1

        for ckey, entry in best_per_contestant.items():
            stats[ckey]["ranked"] += 1
            if entry.get("rank") == 1:
                stats[ckey]["wins"] += 1
            rel = entry.get("relative", 1.0)
            if rel and rel > 0:
                stats[ckey]["ratios"].append(rel)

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
    """Return an official 16x16 programming language icon + label for Markdown table cells."""
    low = language.lower()
    invert_dark = False
    url = ""

    if "rust" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/rust/rust-original.svg"
        invert_dark = True
    elif "holyphp" in low or "hphp" in low:
        url = "assets/hphp-logo.jpg"
    elif "holyc" in low:
        url = "https://raw.githubusercontent.com/Jamesbarford/holyc-lang/main/assets/holyc-logo.png"
    elif "php" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/php/php-original.svg"
    elif "go" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/go/go-original.svg"
    elif "lua" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/lua/lua-original.svg"
    elif "python" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg"
    elif "ruby" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/ruby/ruby-original.svg"
    elif "lolcat" in low or "lolcode" in low:
        url = "https://cdn.jsdelivr.net/gh/vscode-icons/vscode-icons@master/icons/file_type_lolcode.svg"
    elif "c++" in low or "cpp" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/cplusplus/cplusplus-original.svg"
    elif "c#" in low or "csharp" in low or ".net" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/csharp/csharp-original.svg"
    elif low.strip() == "c" or low.startswith("c "):
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/c/c-original.svg"
    elif "typescript" in low or low.strip() == "ts":
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/typescript/typescript-original.svg"
    elif "javascript" in low or low.strip() == "js":
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg"
    elif "lisp" in low or "sbcl" in low:
        url = "https://cdn.simpleicons.org/commonlisp"
        invert_dark = True
    elif "elixir" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/elixir/elixir-original.svg"
    elif "crystal" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/crystal/crystal-original.svg"
        invert_dark = True
    elif "zig" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/zig/zig-original.svg"
    elif "java" in low and "javascript" not in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg"
    elif "kotlin" in low:
        url = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/kotlin/kotlin-original.svg"
    elif "asm" in low or "nasm" in low:
        url = "https://cdn.jsdelivr.net/gh/PKief/vscode-material-icon-theme@main/icons/assembly.svg"

    if not url:
        return html.escape(language)

    cls = "lang-icon lang-icon-invert-dark" if invert_dark else "lang-icon"
    width_attr = '20' if url == "assets/hphp-logo.jpg" else '16'
    if url == "assets/hphp-logo.jpg":
        cls = "lang-icon lang-icon-hphp"
    return f'<span class="lang-chip"><img class="{cls}" src="{url}" width="{width_attr}" height="16" alt="" loading="lazy" /><span>{html.escape(language)}</span></span>'


def short_utc_ts(iso: str) -> str:
    """Format an ISO-8601 UTC timestamp concisely as YYYY-MM-DD HH:MM UTC."""
    if not iso:
        return "—"
    m = re.match(r"^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})", iso)
    return f"{m.group(1)} {m.group(2)} UTC" if m else iso


def short_cpu_name(cpu: str) -> str:
    """Compact CPU model strings for narrow history sub-tables."""
    if not cpu:
        return "—"
    cleaned = cpu.replace("(R)", "").replace("(TM)", "")
    cleaned = re.sub(r"\s+Processor$", "", cleaned).strip()
    return re.sub(r"\s{2,}", " ", cleaned)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", value.lower()).strip("-") or "entry"


def _build_history_subtable_html(
    history: list[dict[str, Any]],
    contestant: str,
    fallback_lang: str,
    best_mean: float,
    repos: dict[str, dict[str, Any]],
) -> str:
    repo_url = repos.get(contestant, {}).get("url", "")
    total = len(history)
    rows_html: list[str] = []

    for idx, run in enumerate(history):
        is_best = bool(run.get("is_best"))
        if is_best:
            badge = '<span class="fastest-pill">best</span>'
        elif idx == 0:
            badge = '<span class="latest-tag">latest</span>'
        else:
            badge = f'<span class="run-idx">#{total - idx}</span>'

        iso = run.get("timestamp", "")
        date_cell = (
            f'<span class="run-ts mono" data-iso="{html.escape(iso, quote=True)}" '
            f'title="{html.escape(iso, quote=True)}">{html.escape(short_utc_ts(iso))}</span>'
            if iso
            else "—"
        )

        sha = run.get("commit", "")
        full_sha = run.get("full_sha", sha)
        if repo_url and full_sha:
            c_url = repo_commit_url(repo_url, full_sha)
            commit_cell = f'<a class="mono" href="{html.escape(c_url, quote=True)}"><code>{html.escape(sha or full_sha[:7])}</code></a>'
        elif sha:
            commit_cell = f"<code>{html.escape(sha)}</code>"
        else:
            commit_cell = "—"

        lang_str = run.get("language") or fallback_lang
        lang_cell = lang_icon_html(lang_str) if lang_str else "—"

        run_mean = run["mean"]
        mean_std = f"{fmt_time(run_mean)} &plusmn; {fmt_time(run.get('stddev', 0.0))}"
        rng = f"{fmt_time(run['min'])} &hellip; {fmt_time(run['max'])}"

        if is_best:
            delta_cell = '<span class="best-delta">&mdash;</span>'
        elif best_mean > 0:
            pct = ((run_mean / best_mean) - 1.0) * 100.0
            delta_cell = f"+{pct:.1f}%"
        else:
            delta_cell = "&mdash;"

        full_cpu = run.get("cpu", "")
        cpu_disp = short_cpu_name(full_cpu)
        cpu_cell = f'<span class="cpu-label" title="{html.escape(full_cpu, quote=True)}">{html.escape(cpu_disp)}</span>'

        row_cls = ' class="history-best-row"' if is_best else ""
        rows_html.append(
            f"<tr{row_cls}>"
            f"<td>{badge}</td>"
            f"<td>{date_cell}</td>"
            f"<td>{commit_cell}</td>"
            f"<td>{lang_cell}</td>"
            f'<td class="num">{mean_std}</td>'
            f'<td class="num">{delta_cell}</td>'
            f'<td class="num">{rng}</td>'
            f"<td>{cpu_cell}</td>"
            f"</tr>"
        )

    return (
        '<div class="history-panel">'
        '<table class="history-table">'
        "<thead><tr>"
        "<th>Run</th><th>Date</th><th>Commit</th><th>Language</th>"
        '<th class="num">Mean &plusmn; &sigma;</th><th class="num">vs Best</th>'
        '<th class="num">Min &hellip; Max</th><th>CPU</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table>"
        "</div>"
    )


def complexity_html(entry: dict[str, Any]) -> str:
    comp = entry.get("complexity", "")
    if not comp:
        return "&mdash;"
    note = entry.get("complexity_note") or "Approximate time complexity"
    disp = comp if comp.startswith("~") else f"~{comp}"
    return f'<code class="complexity-tag" title="{html.escape(note, quote=True)}">{html.escape(disp)}</code>'


def build_puzzle_table_html(
    puzzle: dict[str, Any], repos: dict[str, dict[str, Any]]
) -> str:
    """Render a puzzle table as contiguous HTML (no blank lines) with expandable run history."""
    day = puzzle["day"]
    part = puzzle["part"]
    rows_html: list[str] = []

    for e in puzzle.get("entries", []):
        name = html.escape(contestant_display_name(e, repos))
        lang_raw = e.get("language", "")
        lang_cell = lang_icon_html(lang_raw) if lang_raw else "&mdash;"
        comp_cell = complexity_html(e)
        status = e.get("status")

        if status == "ranked":
            rank = e.get("rank", 0)
            rank_cell = (
                f'<span class="rank-{rank}">#{rank}</span>'
                if rank in (1, 2, 3)
                else f"#{rank}"
            )
            rel = e.get("relative", 1.0)
            rel_str = (
                '<span class="fastest-pill">1.00&times;</span>'
                if rank == 1
                else f"{rel:.2f}&times;"
            )
            mean_std = f"{fmt_time(e['mean'])} &plusmn; {fmt_time(e.get('stddev', 0.0))}"
            rng = f"{fmt_time(e['min'])} &hellip; {fmt_time(e['max'])}"
            out_raw = e.get("output", "")
            if len(out_raw) > 36:
                out_raw = out_raw[:33] + "..."
            out_cell = f"<code>{html.escape(out_raw)}</code>" if out_raw else "&mdash;"

            notice = e.get("notice")
            notice_html = (
                f' <span class="notice-tag">{html.escape(notice)}</span>'
                if notice
                else ""
            )

            history = e.get("history", [])
            has_history = len(history) > 1
            if has_history:
                slug = _slugify(e.get("id") or e.get("contestant") or e.get("label", "entry"))
                hist_id = f"hist-d{day}-p{part}-{slug}"
                caret = '<span class="expand-caret" aria-hidden="true">&#9656;</span>'
                count_badge = f' <span class="run-count">{len(history)} runs</span>'
                name_cell = f"{caret}<strong>{name}</strong>{notice_html}{count_badge}"
                rows_html.append(
                    f'<tr class="bench-row has-history" tabindex="0" role="button" '
                    f'aria-expanded="false" aria-controls="{hist_id}" '
                    f'data-target="{hist_id}" '
                    f'title="Click to expand {len(history)} benchmark runs">'
                    f'<td class="num">{rank_cell}</td>'
                    f"<td>{name_cell}</td>"
                    f"<td>{lang_cell}</td>"
                    f"<td>{comp_cell}</td>"
                    f'<td class="num">{mean_std}</td>'
                    f'<td class="num">{rng}</td>'
                    f'<td class="num">{rel_str}</td>'
                    f'<td class="num">{out_cell}</td>'
                    f"</tr>"
                )
                subtable = _build_history_subtable_html(
                    history,
                    e.get("contestant", ""),
                    lang_raw,
                    e["mean"],
                    repos,
                )
                rows_html.append(
                    f'<tr class="history-row" id="{hist_id}" hidden>'
                    f'<td colspan="8">{subtable}</td>'
                    f"</tr>"
                )
            else:
                name_cell = f"<strong>{name}</strong>{notice_html}"
                rows_html.append(
                    f'<tr class="bench-row">'
                    f'<td class="num">{rank_cell}</td>'
                    f"<td>{name_cell}</td>"
                    f"<td>{lang_cell}</td>"
                    f"<td>{comp_cell}</td>"
                    f'<td class="num">{mean_std}</td>'
                    f'<td class="num">{rng}</td>'
                    f'<td class="num">{rel_str}</td>'
                    f'<td class="num">{out_cell}</td>'
                    f"</tr>"
                )
        elif status == "disqualified":
            reason = html.escape(e.get("reason", "disqualified"))
            rows_html.append(
                f'<tr class="bench-row">'
                f'<td class="num"><span class="dq-note">DQ</span></td>'
                f"<td><del>{name}</del></td>"
                f"<td>{lang_cell}</td>"
                f"<td>{comp_cell}</td>"
                f'<td class="num">&mdash;</td>'
                f'<td class="num">&mdash;</td>'
                f'<td class="num"><span class="dq-note">disqualified ({reason})</span></td>'
                f'<td class="num">&mdash;</td>'
                f"</tr>"
            )
        else:
            reason = html.escape(e.get("reason", "failed"))
            rows_html.append(
                f'<tr class="bench-row">'
                f'<td class="num"><span class="dq-note">ERR</span></td>'
                f"<td>{name}</td>"
                f"<td>{lang_cell}</td>"
                f"<td>{comp_cell}</td>"
                f'<td class="num">&mdash;</td>'
                f'<td class="num">&mdash;</td>'
                f'<td class="num"><span class="dq-note">error ({reason})</span></td>'
                f'<td class="num">&mdash;</td>'
                f"</tr>"
            )

    return (
        '<div class="table-wrap">'
        '<table class="bench-table">'
        "<thead><tr>"
        '<th class="num">#</th>'
        "<th>Contestant</th>"
        "<th>Language</th>"
        "<th>Complexity</th>"
        '<th class="num">Mean &plusmn; &sigma;</th>'
        '<th class="num">Min &hellip; Max</th>'
        '<th class="num">Relative</th>'
        '<th class="num">Output</th>'
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table>"
        "</div>"
    )


def collect_hall_of_shame(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Return permanent Hall of Shame records from state, or derive from puzzles if absent."""
    stored = state.get("hall_of_shame")
    if isinstance(stored, list):
        return sorted(stored, key=lambda x: -x.get("relative", 0.0))

    items: list[dict[str, Any]] = []
    for p in state.get("puzzles", []):
        ranked = [e for e in p.get("entries", []) if e.get("status") == "ranked"]
        if not ranked:
            continue
        fastest = ranked[0]
        for e in ranked:
            rel = e.get("relative", 1.0)
            explicit = e.get("hall_of_shame")
            if rel >= HALL_OF_SHAME_THRESHOLD or explicit:
                is_honorary = bool(explicit) and rel < HALL_OF_SHAME_THRESHOLD
                reason = (
                    str(explicit)
                    if explicit
                    else f"\u2265 {int(HALL_OF_SHAME_THRESHOLD)}\u00d7 slower than fastest"
                )
                items.append(
                    {
                        "day": p["day"],
                        "part": p["part"],
                        "contestant": e.get("contestant", ""),
                        "label": e.get("label", ""),
                        "language": e.get("language", ""),
                        "complexity": e.get("complexity", ""),
                        "complexity_note": e.get("complexity_note", ""),
                        "notice": e.get("notice", ""),
                        "mean": e["mean"],
                        "stddev": e.get("stddev", 0.0),
                        "relative": rel,
                        "commit": e.get("best_commit", ""),
                        "full_sha": e.get("best_full_sha", ""),
                        "fastest_contestant": fastest.get("contestant", ""),
                        "fastest_label": fastest.get("label", ""),
                        "fastest_language": fastest.get("language", ""),
                        "fastest_mean": fastest["mean"],
                        "is_honorary": is_honorary,
                        "reason": reason,
                        "retired": False,
                    }
                )
    items.sort(key=lambda x: -x["relative"])
    return items


def build_hall_of_shame_html(
    shame_items: list[dict[str, Any]], repos: dict[str, dict[str, Any]]
) -> str:
    """Render the Hall of Shame tab panel as contiguous HTML (no blank lines)."""
    intro = (
        '<p class="shame-intro">'
        "Permanent Hall of Shame for submissions <strong>&ge; 25&times;</strong> slower than their puzzle&rsquo;s "
        "fastest solution, plus honorary absurd matchups. Entries remain here forever."
        "</p>"
    )
    if not shame_items:
        return (
            '<section id="tab-shame" class="tab-panel" hidden>'
            f"{intro}"
            '<p class="muted">No submissions currently qualify for the Hall of Shame.</p>'
            "</section>"
        )

    rows_html: list[str] = []
    for item in shame_items:
        day = item["day"]
        part = item["part"]
        rel = item["relative"]
        ckey = item.get("contestant", "")
        name = html.escape(
            contestant_display_name(
                {"contestant": ckey, "label": item.get("label", "")}, repos
            )
        )
        notice = item.get("notice")
        notice_html = (
            f' <span class="notice-tag">{html.escape(notice)}</span>'
            if notice
            else ""
        )
        hon_html = (
            ' <span class="honorary-tag">Honorary</span>'
            if item.get("is_honorary")
            else ""
        )
        retired_html = (
            ' <span class="notice-tag">Retired</span>'
            if item.get("retired")
            else ""
        )
        lang_raw = item.get("language", "")
        lang_cell = lang_icon_html(lang_raw) if lang_raw else "&mdash;"
        comp_cell = complexity_html(item)
        mean_std = f"{fmt_time(item['mean'])} &plusmn; {fmt_time(item.get('stddev', 0.0))}"

        f_ckey = item.get("fastest_contestant", "")
        f_name = html.escape(
            contestant_display_name(
                {"contestant": f_ckey, "label": item.get("fastest_label", "")}, repos
            )
        )
        f_lang = html.escape(item.get("fastest_language", ""))
        f_time = fmt_time(item["fastest_mean"])
        vs_fastest = f"{f_name} ({f_lang}) &middot; {f_time}"

        rel_pill = f'<span class="shame-pill">{rel:.2f}&times;</span>'
        reason_text = html.escape(item.get("reason", ""))
        sha = item.get("commit", "")
        full_sha = item.get("full_sha", sha)
        repo_url = repos.get(ckey, {}).get("url", "")
        if repo_url and full_sha:
            c_url = repo_commit_url(repo_url, full_sha)
            commit_badge = f' <a class="mono" href="{html.escape(c_url, quote=True)}"><code>{html.escape(sha or full_sha[:7])}</code></a>'
        elif sha:
            commit_badge = f" <code>{html.escape(sha)}</code>"
        else:
            commit_badge = ""
        reason_cell = f"{reason_text}{commit_badge}"

        rows_html.append(
            f"<tr>"
            f'<td><a href="#day-{day}" class="shame-puzzle-link">Day {day} &middot; P{part}</a></td>'
            f"<td><strong>{name}</strong>{notice_html}{hon_html}{retired_html}</td>"
            f"<td>{lang_cell}</td>"
            f"<td>{comp_cell}</td>"
            f'<td class="num">{mean_std}</td>'
            f"<td>{vs_fastest}</td>"
            f'<td class="num">{rel_pill}</td>'
            f"<td>{reason_cell}</td>"
            f"</tr>"
        )

    return (
        '<section id="tab-shame" class="tab-panel" hidden>'
        f"{intro}"
        '<div class="table-wrap">'
        '<table class="bench-table shame-table">'
        "<thead><tr>"
        "<th>Puzzle</th>"
        "<th>Contestant</th>"
        "<th>Language</th>"
        "<th>Complexity</th>"
        '<th class="num">Mean &plusmn; &sigma;</th>'
        "<th>vs Fastest</th>"
        '<th class="num">Relative</th>'
        "<th>Reason</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table>"
        "</div>"
        "</section>"
    )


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

    shame_items = collect_hall_of_shame(state)
    tabs_html = (
        '<div class="view-tabs" role="tablist" aria-label="Views">'
        '<button type="button" class="view-tab active" role="tab" aria-selected="true" data-tab="benchmarks">Benchmarks</button>'
        f'<button type="button" class="view-tab" role="tab" aria-selected="false" data-tab="shame">Hall of Shame <span class="tab-count">{len(shame_items)}</span></button>'
        "</div>"
    )

    lines: list[str] = [
        "% Advent of Code 2026 — Benchmarks",
        "",
        f'<p class="meta-line">{" · ".join(meta_parts)}</p>',
        "",
        tabs_html,
        "",
        build_hall_of_shame_html(shame_items, repos),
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
            else f"#{idx}"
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
                    build_puzzle_table_html(p, repos),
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
  --shame-fg: #a63d40;
  --shame-bg: rgba(166, 61, 64, 0.11);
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
  --shame-fg: #e88388;
  --shame-bg: rgba(232, 131, 136, 0.14);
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
  --shame-fg: #eb8488;
  --shame-bg: rgba(235, 132, 136, 0.14);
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
    max-width: 1040px;
  }
}

@media (max-width: 640px) {
  body.rustdoc {
    padding: 20px 16px 40px;
  }
}

/* Tables */
body.rustdoc div:has(> table),
.table-wrap {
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
  text-align: left;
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

.num,
.bench-table:not(.shame-table) td:nth-child(n+5) {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.complexity-tag {
  white-space: nowrap;
  font-size: 0.82em;
  color: var(--fg);
  background: var(--code-bg);
  border: 1px solid var(--border);
  padding: 1px 6px;
  border-radius: 4px;
  cursor: help;
}

.bench-table:not(.shame-table) td:first-child,
.bench-table:not(.shame-table) th:first-child {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.shame-table th.num,
.shame-table td.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.view-tabs {
  display: flex;
  gap: 8px;
  border-bottom: 1px solid var(--border);
  margin: 0 0 22px;
}

.view-tab {
  appearance: none;
  background: none;
  border: 0;
  border-bottom: 2px solid transparent;
  padding: 8px 14px;
  margin-bottom: -1px;
  font: inherit;
  font-size: 0.92rem;
  font-weight: 500;
  color: var(--muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.view-tab:hover {
  color: var(--heading);
}

.view-tab.active {
  color: var(--heading);
  font-weight: 600;
  border-bottom-color: var(--link);
}

.tab-count {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--shame-fg);
  background: var(--shame-bg);
}

.tab-panel[hidden] {
  display: none;
}

.shame-intro {
  margin: 0 0 14px;
  color: var(--muted);
  font-size: 0.92rem;
}

.shame-pill {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--shame-bg);
  color: var(--shame-fg);
  font-weight: 600;
  font-size: 0.86em;
}

.honorary-tag {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 0.73rem;
  font-weight: 500;
  color: var(--shame-fg);
  background: var(--shame-bg);
  vertical-align: middle;
}

tbody tr:hover {
  background: var(--row-hover);
}

.bench-row.has-history {
  cursor: pointer;
}

.bench-row.has-history:focus-visible {
  outline: 2px solid var(--link);
  outline-offset: -2px;
}

.bench-row.has-history.is-expanded {
  background: var(--row-hover);
}

.expand-caret {
  display: inline-block;
  width: 1em;
  margin-right: 4px;
  color: var(--muted);
  transition: transform 0.14s ease, color 0.14s ease;
}

.bench-row.has-history:hover .expand-caret,
.bench-row.has-history.is-expanded .expand-caret {
  color: var(--heading);
}

.bench-row.has-history.is-expanded .expand-caret {
  transform: rotate(90deg);
}

.run-count {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 0.73rem;
  font-weight: 500;
  color: var(--muted);
  background: var(--code-bg);
  border: 1px solid var(--border);
  vertical-align: middle;
}

.history-row[hidden] {
  display: none;
}

.history-row:hover {
  background: transparent;
}

.history-row > td {
  padding: 0;
  background: var(--sidebar-bg);
  border-bottom: 1px solid var(--border);
}

.history-panel {
  padding: 10px 14px 12px 26px;
  overflow-x: auto;
}

.history-table {
  width: 100%;
  margin: 0;
  font-size: 0.83rem;
}

.history-table thead th {
  background: transparent;
  border-top: 0;
  padding: 5px 8px;
  font-size: 0.72rem;
}

.history-table tbody td {
  padding: 6px 8px;
  border-bottom: 1px solid var(--border);
}

.history-table tbody tr:last-child td {
  border-bottom: 0;
}

.history-best-row {
  background: var(--fastest-bg);
}

.history-best-row:hover {
  background: var(--fastest-bg);
}

.latest-tag,
.run-idx {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 0.78em;
  font-weight: 500;
  color: var(--muted);
  background: var(--code-bg);
  border: 1px solid var(--border);
}

.best-delta {
  color: var(--fastest-fg);
  font-weight: 600;
}

.cpu-label {
  color: var(--muted);
  font-size: 0.82em;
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
  width: 16px;
  height: 16px;
  object-fit: contain;
}

.lang-icon-hphp {
  width: 20px;
  height: 16px;
  border-radius: 3px;
  object-fit: cover;
}

.notice-tag {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--muted);
  background: var(--code-bg);
  border: 1px solid var(--border);
  vertical-align: middle;
}

html[data-theme="dark"] .lang-icon-invert-dark,
html[data-theme="ayu"] .lang-icon-invert-dark {
  filter: invert(0.88);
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

  document.querySelectorAll(".run-ts[data-iso]").forEach(function (el) {
    var iso = el.getAttribute("data-iso");
    var d = iso ? new Date(iso) : null;
    if (d && !isNaN(d.getTime())) {
      el.textContent = d.toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit"
      });
      el.title = iso;
    }
  });

  function toggleRow(row) {
    var targetId = row.getAttribute("data-target");
    if (!targetId) return;
    var panelRow = document.getElementById(targetId);
    if (!panelRow) return;
    var expanded = row.getAttribute("aria-expanded") === "true";
    var next = !expanded;
    row.setAttribute("aria-expanded", next ? "true" : "false");
    row.classList.toggle("is-expanded", next);
    panelRow.hidden = !next;
  }

  document.querySelectorAll(".bench-row.has-history").forEach(function (row) {
    row.addEventListener("click", function (ev) {
      if (ev.target && ev.target.closest && ev.target.closest("a")) return;
      toggleRow(row);
    });
    row.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        toggleRow(row);
      }
    });
  });

  var tabBar = document.querySelector(".view-tabs");
  var shamePanel = document.getElementById("tab-shame");
  var tabButtons = document.querySelectorAll(".view-tab");
  var benchNodes = [];
  if (tabBar) {
    var cur = tabBar.nextElementSibling;
    while (cur && !cur.classList.contains("doc-footer") && cur.tagName !== "SCRIPT") {
      if (cur !== shamePanel) benchNodes.push(cur);
      cur = cur.nextElementSibling;
    }
  }

  function switchTab(tabName) {
    var showShame = tabName === "shame" && !!shamePanel;
    tabButtons.forEach(function (btn) {
      var active = btn.getAttribute("data-tab") === (showShame ? "shame" : "benchmarks");
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    if (shamePanel) shamePanel.hidden = !showShame;
    benchNodes.forEach(function (node) {
      node.hidden = showShame;
    });
  }

  tabButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = btn.getAttribute("data-tab") || "benchmarks";
      switchTab(target);
      if (history && history.replaceState) {
        if (target === "shame") {
          history.replaceState(null, "", "#hall-of-shame");
        } else if (window.location.hash === "#hall-of-shame") {
          history.replaceState(null, "", window.location.pathname + window.location.search);
        }
      }
    });
  });

  document.querySelectorAll("nav#rustdoc a, .shame-puzzle-link").forEach(function (link) {
    link.addEventListener("click", function () {
      switchTab("benchmarks");
    });
  });

  if (window.location.hash === "#hall-of-shame") {
    switchTab("shame");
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

    assets_dir = WORKSPACE / "assets"
    if assets_dir.exists():
        shutil.copytree(assets_dir, DIST_DIR / "assets", dirs_exist_ok=True)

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
