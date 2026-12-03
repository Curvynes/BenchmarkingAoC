#!/usr/bin/env python3
"""Generate a minimalistic rustdoc-inspired static leaderboard from results/state.json."""

from __future__ import annotations

import html
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent.parent
STATE_PATH = WORKSPACE / "results" / "state.json"
DIST_DIR = WORKSPACE / "dist"


def fmt_time(seconds: float) -> str:
    ms = seconds * 1000.0
    if ms < 1.0:
        return f"{seconds * 1_000_000.0:.1f} µs"
    if ms < 1000.0:
        return f"{ms:.2f} ms"
    return f"{seconds:.3f} s"


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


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
                    "ratios": [],
                    "url": "",
                    "sha": "",
                    "full_sha": "",
                }
            if entry.get("status") == "ranked":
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


def render_css() -> str:
    return """:root,
html[data-theme="light"] {
  --bg: #ffffff;
  --fg: #111111;
  --muted: #666666;
  --sidebar-bg: #f7f7f7;
  --border: #e5e5e5;
  --link: #3873ad;
  --code-bg: #f4f4f4;
}

html[data-theme="dark"] {
  --bg: #1e1e1e;
  --fg: #dcdcdc;
  --muted: #8e8e8e;
  --sidebar-bg: #252525;
  --border: #333333;
  --link: #d2991d;
  --code-bg: #2a2a2a;
}

html[data-theme="ayu"] {
  --bg: #0f1419;
  --fg: #c5c5c5;
  --muted: #6e7781;
  --sidebar-bg: #14191f;
  --border: #222a33;
  --link: #39bae6;
  --code-bg: #171d24;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  font-size: 15px;
  scroll-behavior: smooth;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: "Fira Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  line-height: 1.55;
  display: flex;
  min-height: 100vh;
}

code,
.mono,
.num {
  font-family: "Source Code Pro", "JetBrains Mono", Consolas, Menlo, monospace;
}

.num {
  font-variant-numeric: tabular-nums;
  text-align: right;
  white-space: nowrap;
}

a {
  color: var(--link);
  text-decoration: none;
}

a:hover {
  text-decoration: underline;
}

/* Sidebar */
.sidebar {
  width: 196px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border);
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  padding: 24px 16px;
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}

.sidebar-title {
  font-weight: 700;
  font-size: 1rem;
  color: var(--fg);
}

.sidebar-sub {
  font-size: 0.8rem;
  color: var(--muted);
  margin-bottom: 18px;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1;
}

.sidebar-nav a {
  color: var(--fg);
  padding: 2px 0;
}

.sidebar-nav a:hover {
  color: var(--link);
}

.nav-group {
  margin-top: 10px;
}

.nav-label {
  font-size: 0.78rem;
  color: var(--muted);
  margin-bottom: 2px;
}

.nav-sub {
  display: flex;
  flex-direction: column;
  padding-left: 10px;
  gap: 2px;
}

.nav-sub a {
  font-size: 0.86rem;
  color: var(--link);
}

.theme-switch {
  margin-top: 20px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  font-size: 0.82rem;
  color: var(--muted);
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
  color: var(--fg);
  text-decoration: underline;
}

/* Main Document */
main {
  flex: 1;
  min-width: 0;
  max-width: 860px;
  padding: 32px 40px 56px;
}

h1 {
  margin: 0 0 4px;
  font-size: 1.55rem;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.meta-line {
  margin: 0 0 28px;
  font-size: 0.86rem;
  color: var(--muted);
}

section {
  margin-bottom: 34px;
}

h2 {
  margin: 0 0 10px;
  font-size: 1.15rem;
  font-weight: 600;
  padding-bottom: 5px;
  border-bottom: 1px solid var(--border);
}

h3 {
  margin: 18px 0 8px;
  font-size: 0.96rem;
  font-weight: 600;
  color: var(--muted);
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}

th,
td {
  padding: 7px 10px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: baseline;
}

th {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--muted);
}

th.num {
  text-align: right;
}

td.rank {
  width: 36px;
  color: var(--muted);
}

td.fastest {
  font-weight: 600;
}

code {
  background: var(--code-bg);
  padding: 1px 5px;
  border-radius: 2px;
  font-size: 0.85em;
}

tr.dq td {
  color: var(--muted);
}

tr.dq td.name {
  text-decoration: line-through;
}

tr.dq td.note {
  font-style: italic;
}

details summary {
  cursor: pointer;
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--fg);
  padding: 6px 0;
}

details table {
  margin-top: 8px;
}

footer {
  margin-top: 40px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  font-size: 0.82rem;
  color: var(--muted);
}

@media (max-width: 780px) {
  body {
    flex-direction: column;
  }
  .sidebar {
    width: 100%;
    height: auto;
    position: static;
    border-right: 0;
    border-bottom: 1px solid var(--border);
    padding: 14px 16px;
  }
  .sidebar-nav {
    flex-direction: row;
    flex-wrap: wrap;
    gap: 6px 14px;
  }
  .nav-group {
    margin-top: 0;
    display: flex;
    align-items: baseline;
    gap: 6px;
  }
  .nav-sub {
    flex-direction: row;
    padding-left: 0;
    gap: 8px;
  }
  .theme-switch {
    margin-top: 10px;
    padding-top: 8px;
  }
  main {
    padding: 20px 16px 40px;
  }
}
"""


def render_js() -> str:
    return """(function () {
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

  try {
    setTheme(localStorage.getItem(KEY) || "light");
  } catch (_) {
    setTheme("light");
  }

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
"""


def render_html(state: dict[str, Any]) -> str:
    generated_at = state.get("generated_at", "")
    env = state.get("environment", {})
    repos = state.get("repos", {})
    puzzles = state.get("puzzles", [])
    standings = compute_standings(state)
    toolchains = env.get("toolchains", {})
    hf_ver = toolchains.get("hyperfine", "hyperfine")

    by_day: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for p in puzzles:
        by_day[p["day"]].append(p)

    # Sidebar day links
    sidebar_days: list[str] = []
    for day in sorted(by_day.keys()):
        part_links = "".join(
            f'<a href="#day-{day}-part-{p["part"]}">Part {p["part"]}</a>'
            for p in sorted(by_day[day], key=lambda x: x["part"])
        )
        sidebar_days.append(
            f'<div class="nav-group">'
            f'<div class="nav-label">Day {day}</div>'
            f'<div class="nav-sub">{part_links}</div>'
            f"</div>"
        )

    # Standings table rows
    standings_rows: list[str] = []
    for idx, row in enumerate(standings, start=1):
        geo_str = f"{row['geo_mean']:.2f}&times;" if row["geo_mean"] != float("inf") else "&mdash;"
        commit_cell = (
            f'<a class="mono" href="{esc(repo_commit_url(row["url"], row["full_sha"]))}" '
            f'target="_blank" rel="noopener">{esc(row["sha"])}</a>'
            if row["url"]
            else "&mdash;"
        )
        standings_rows.append(
            f"<tr>"
            f'<td class="rank mono">{idx}</td>'
            f"<td>{esc(row['name'])}</td>"
            f'<td class="num">{row["wins"]}</td>'
            f'<td class="num">{row["ranked"]}</td>'
            f'<td class="num">{geo_str}</td>'
            f"<td>{commit_cell}</td>"
            f"</tr>"
        )

    # Puzzles grouped by day
    days_html: list[str] = []
    for day in sorted(by_day.keys()):
        parts_html: list[str] = []
        for p in sorted(by_day[day], key=lambda x: x["part"]):
            part = p["part"]
            sec_id = f"day-{day}-part-{part}"
            rows: list[str] = []
            for e in p.get("entries", []):
                name = contestant_display_name(e, repos)
                lang = e.get("language", "")
                status = e.get("status")
                if status == "ranked":
                    rank = e.get("rank", 0)
                    rel = e.get("relative", 1.0)
                    rel_str = "1.00&times;" if rel == 1.0 else f"{rel:.2f}&times;"
                    rel_cls = "num fastest" if rank == 1 else "num"
                    range_str = f"{fmt_time(e['min'])} &hellip; {fmt_time(e['max'])}"
                    out_str = e.get("output", "")
                    if len(out_str) > 36:
                        out_str = out_str[:33] + "..."
                    out_cell = f"<code>{esc(out_str)}</code>" if out_str else "&mdash;"
                    rows.append(
                        f"<tr>"
                        f'<td class="rank mono">{rank}</td>'
                        f"<td>{esc(name)}</td>"
                        f"<td>{esc(lang)}</td>"
                        f'<td class="num">{esc(fmt_time(e["mean"]))}</td>'
                        f'<td class="num">{esc(fmt_time(e.get("stddev", 0.0)))}</td>'
                        f'<td class="num">{esc(range_str)}</td>'
                        f'<td class="{rel_cls}">{rel_str}</td>'
                        f'<td class="num">{out_cell}</td>'
                        f"</tr>"
                    )
                elif status == "disqualified":
                    reason = e.get("reason", "disqualified")
                    rows.append(
                        f'<tr class="dq">'
                        f'<td class="rank mono">DQ</td>'
                        f'<td class="name">{esc(name)}</td>'
                        f"<td>{esc(lang)}</td>"
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num note">disqualified ({esc(reason)})</td>'
                        f'<td class="num">&mdash;</td>'
                        f"</tr>"
                    )
                else:
                    reason = e.get("reason", "failed")
                    rows.append(
                        f'<tr class="dq">'
                        f'<td class="rank mono">ERR</td>'
                        f'<td class="name">{esc(name)}</td>'
                        f"<td>{esc(lang)}</td>"
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num">&mdash;</td>'
                        f'<td class="num note">error ({esc(reason)})</td>'
                        f'<td class="num">&mdash;</td>'
                        f"</tr>"
                    )

            parts_html.append(
                f'<h3 id="{sec_id}">Part {part}</h3>'
                f'<div class="table-wrap"><table>'
                f"<thead><tr>"
                f"<th>#</th><th>Contestant</th><th>Language</th>"
                f'<th class="num">Mean</th><th class="num">&plusmn; &sigma;</th>'
                f'<th class="num">Min &hellip; Max</th><th class="num">Relative</th>'
                f'<th class="num">Output</th>'
                f"</tr></thead>"
                f"<tbody>{''.join(rows)}</tbody>"
                f"</table></div>"
            )

        days_html.append(
            f'<section id="day-{day}">'
            f"<h2>Day {day}</h2>"
            f"{''.join(parts_html)}"
            f"</section>"
        )

    # Repositories table
    repo_rows: list[str] = []
    for info in repos.values():
        web = repo_web_url(info["url"])
        slug = repo_slug(info["url"])
        c_url = repo_commit_url(info["url"], info.get("full_sha", info["sha"]))
        repo_rows.append(
            f"<tr>"
            f"<td>{esc(info['name'])}</td>"
            f'<td><a class="mono" href="{esc(web)}" target="_blank" rel="noopener">{esc(slug)}</a></td>'
            f'<td><a class="mono" href="{esc(c_url)}" target="_blank" rel="noopener">{esc(info["sha"])}</a></td>'
            f'<td class="mono">{esc(info.get("commit_date", ""))}</td>'
            f"<td>{esc(info.get('commit_message', ''))}</td>"
            f"</tr>"
        )

    # Runner & toolchains disclosure rows
    tool_rows: list[str] = []
    for field in ("runner", "os", "kernel", "cpu", "cores", "memory"):
        val = env.get(field)
        if val is not None and val != "":
            label = f"{val} vCPU" if field == "cores" else str(val)
            tool_rows.append(
                f'<tr><td class="mono">{esc(field)}</td><td class="mono">{esc(label)}</td></tr>'
            )
    for k, v in toolchains.items():
        tool_rows.append(
            f'<tr><td class="mono">{esc(k)}</td><td class="mono">{esc(v)}</td></tr>'
        )

    cpu_str = env.get("cpu", "unknown")
    spec_bits: list[str] = []
    if env.get("cores"):
        spec_bits.append(f"{env['cores']} vCPU")
    if env.get("memory"):
        spec_bits.append(str(env["memory"]))
    cpu_display = f"{cpu_str} ({', '.join(spec_bits)})" if spec_bits else cpu_str

    meta_parts = [
        f'Updated <span id="generated-at" class="mono" data-iso="{esc(generated_at)}">{esc(generated_at)}</span>'
    ]
    if env.get("runner"):
        meta_parts.append(esc(env["runner"]))
    meta_parts.append(esc(cpu_display))
    if env.get("os"):
        meta_parts.append(esc(env["os"]))

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Advent of Code 2026 — Benchmarks</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fira+Sans:wght@400;600;700&family=Source+Code+Pro:wght@400;600&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="rustdoc.css" />
</head>
<body>
  <aside class="sidebar">
    <a class="sidebar-title" href="#top">AoC 2026</a>
    <div class="sidebar-sub">hyperfine</div>
    <nav class="sidebar-nav" aria-label="Navigation">
      <a href="#standings">Standings</a>
      {''.join(sidebar_days)}
      <div class="nav-group">
        <div class="nav-label">Info</div>
        <div class="nav-sub">
          <a href="#repositories">Repositories</a>
          <a href="#runner">Runner</a>
        </div>
      </div>
    </nav>
    <div class="theme-switch" aria-label="Theme">
      <button type="button" class="theme-btn active" data-theme="light">light</button>
      &middot;
      <button type="button" class="theme-btn" data-theme="dark">dark</button>
      &middot;
      <button type="button" class="theme-btn" data-theme="ayu">ayu</button>
    </div>
  </aside>

  <main id="top">
    <h1>Advent of Code 2026</h1>
    <p class="meta-line">
      {' &middot; '.join(meta_parts)}
    </p>

    <section id="standings">
      <h2>Standings</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Contestant</th>
              <th class="num">Wins</th>
              <th class="num">Ranked</th>
              <th class="num">Geo. Mean</th>
              <th>Commit</th>
            </tr>
          </thead>
          <tbody>{''.join(standings_rows)}</tbody>
        </table>
      </div>
    </section>

    {''.join(days_html)}

    <section id="repositories">
      <h2>Repositories</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Contestant</th>
              <th>Repo</th>
              <th>Commit</th>
              <th>Date</th>
              <th>Message</th>
            </tr>
          </thead>
          <tbody>{''.join(repo_rows)}</tbody>
        </table>
      </div>
    </section>

    <section id="runner">
      <details>
        <summary>Runner &amp; toolchains ({len(toolchains)})</summary>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Tool</th><th>Version</th></tr>
            </thead>
            <tbody>{''.join(tool_rows)}</tbody>
          </table>
        </div>
      </details>
    </section>

    <footer>
      Updated every 30 min on new commits &middot; <a href="data.json" class="mono">data.json</a>
    </footer>
  </main>

  <script src="rustdoc.js"></script>
</body>
</html>
"""


def main() -> int:
    if not STATE_PATH.exists():
        raise FileNotFoundError(f"Missing {STATE_PATH}. Run scripts/bench.py first.")

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    (DIST_DIR / "index.html").write_text(render_html(state), encoding="utf-8")
    (DIST_DIR / "rustdoc.css").write_text(render_css(), encoding="utf-8")
    (DIST_DIR / "rustdoc.js").write_text(render_js(), encoding="utf-8")
    (DIST_DIR / "data.json").write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    print(f"[site] Generated minimalistic rustdoc leaderboard in {DIST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
