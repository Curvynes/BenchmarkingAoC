#!/usr/bin/env python3
"""Generate a rustdoc-styled static GitHub Pages leaderboard from results/state.json."""

from __future__ import annotations

import html
import json
import math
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
            "errors": 0,
            "ratios": [],
            "url": info["url"],
            "sha": info["sha"],
            "full_sha": info.get("full_sha", info["sha"]),
            "commit_date": info.get("commit_date", ""),
        }

    for puzzle in puzzles:
        for entry in puzzle.get("entries", []):
            ckey = entry.get("contestant", "")
            if ckey not in stats:
                stats[ckey] = {
                    "key": ckey,
                    "name": ckey,
                    "wins": 0,
                    "ranked": 0,
                    "disqualified": 0,
                    "errors": 0,
                    "ratios": [],
                    "url": "",
                    "sha": "",
                    "full_sha": "",
                    "commit_date": "",
                }
            st = stats[ckey]
            status = entry.get("status")
            if status == "ranked":
                st["ranked"] += 1
                if entry.get("rank") == 1:
                    st["wins"] += 1
                rel = entry.get("relative", 1.0)
                if rel and rel > 0:
                    st["ratios"].append(rel)
            elif status == "disqualified":
                st["disqualified"] += 1
            elif status == "error":
                st["errors"] += 1

    rows = list(stats.values())
    for row in rows:
        ratios = row["ratios"]
        if ratios:
            geo = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
            row["geo_mean"] = geo
        else:
            row["geo_mean"] = float("inf")

    rows.sort(key=lambda r: (-r["wins"], -r["ranked"], r["geo_mean"], r["name"].lower()))
    return rows


def repo_commit_url(repo_url: str, full_sha: str) -> str:
    base = repo_url.rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    return f"{base}/commit/{full_sha}"


def repo_web_url(repo_url: str) -> str:
    base = repo_url.rstrip("/")
    if base.endswith(".git"):
        base = base[:-4]
    return base


def lang_badge_class(language: str) -> str:
    low = language.lower()
    if "rust" in low:
        return "badge-rust"
    if "holyphp" in low or "hphp" in low:
        return "badge-hphp"
    if "holyc" in low:
        return "badge-holyc"
    if "php" in low:
        return "badge-php"
    if "go" in low:
        return "badge-go"
    if "lua" in low:
        return "badge-lua"
    if "python" in low:
        return "badge-python"
    if "ruby" in low:
        return "badge-ruby"
    if "lolcat" in low or "lolcode" in low:
        return "badge-lolcat"
    if "c++" in low or "cpp" in low:
        return "badge-cpp"
    if "c#" in low or "csharp" in low or ".net" in low:
        return "badge-csharp"
    if low.strip() == "c" or low.startswith("c "):
        return "badge-c"
    if "typescript" in low or low.strip() == "ts":
        return "badge-ts"
    if "javascript" in low or low.strip() == "js":
        return "badge-js"
    if "lisp" in low or "sbcl" in low:
        return "badge-lisp"
    if "elixir" in low:
        return "badge-elixir"
    if "crystal" in low:
        return "badge-crystal"
    if "zig" in low:
        return "badge-zig"
    if "kotlin" in low:
        return "badge-kotlin"
    if "asm" in low or "nasm" in low:
        return "badge-asm"
    return "badge-default"


def render_css() -> str:
    return """/* ==========================================================================
   aoc2026_bench — Authentic Rustdoc-Inspired Stylesheet
   Themes: Light (default), Dark, Ayu
   ========================================================================== */

:root,
html[data-theme="light"] {
  --main-bg: #ffffff;
  --main-color: #000000;
  --muted-color: #555555;
  --sidebar-bg: #f5f5f5;
  --sidebar-bg-hover: #e5e5e5;
  --sidebar-active-bg: #ffffff;
  --border-color: #e0e0e0;
  --code-bg: #f5f5f5;
  --decl-bg: #f8f8f8;
  --decl-border: #d8d8d8;
  --link-color: #3873ad;
  --link-hover: #255585;
  --search-bg: #ffffff;
  --search-border: #cccccc;
  --search-focus: #66afe9;
  --table-stripe: #fafafa;
  --kbd-bg: #f3f3f3;
  --kbd-border: #cccccc;
  --bar-track: #eceef0;
  --bar-fill: #3873ad;
  --bar-fastest: #2a7b4c;
  --pitfall-bg: #fff6f5;
  --pitfall-border: #c93b2b;
  --pitfall-text: #a5281b;
  --note-bg: #f2f7fc;
  --note-border: #3873ad;

  --badge-rust: #b35900;
  --badge-hphp: #6d4c9c;
  --badge-holyc: #9c6b00;
  --badge-php: #4f5b93;
  --badge-go: #266b8c;
  --badge-lua: #3873ad;
  --badge-python: #2a7b4c;
  --badge-ruby: #a5281b;
  --badge-lolcat: #0d7a6f;
  --badge-c: #525252;
  --badge-cpp: #1f5c99;
  --badge-js: #9e7400;
  --badge-ts: #255585;
  --badge-lisp: #7d3c98;
  --badge-elixir: #6d4c9c;
  --badge-crystal: #3c3c3c;
  --badge-zig: #b86000;
  --badge-kotlin: #7f52ff;
  --badge-csharp: #2a7b4c;
  --badge-asm: #525252;
  --badge-default: #525252;
}

html[data-theme="dark"] {
  --main-bg: #353535;
  --main-color: #dddddd;
  --muted-color: #b0b0b0;
  --sidebar-bg: #505050;
  --sidebar-bg-hover: #444444;
  --sidebar-active-bg: #353535;
  --border-color: #606060;
  --code-bg: #2a2a2a;
  --decl-bg: #2c2c2c;
  --decl-border: #555555;
  --link-color: #d2991d;
  --link-hover: #f0b840;
  --search-bg: #2b2b2b;
  --search-border: #686868;
  --search-focus: #d2991d;
  --table-stripe: #3b3b3b;
  --kbd-bg: #454545;
  --kbd-border: #666666;
  --bar-track: #2a2a2a;
  --bar-fill: #d2991d;
  --bar-fastest: #2bab63;
  --pitfall-bg: #412b2b;
  --pitfall-border: #ff6b6b;
  --pitfall-text: #ff9c9c;
  --note-bg: #2d3844;
  --note-border: #59c2ff;

  --badge-rust: #fdaa5d;
  --badge-hphp: #c69ae8;
  --badge-holyc: #e0af68;
  --badge-php: #8f9be0;
  --badge-go: #4cc2d9;
  --badge-lua: #59c2ff;
  --badge-python: #2bab63;
  --badge-ruby: #ff7b72;
  --badge-lolcat: #5ecfb1;
  --badge-c: #b8b8b8;
  --badge-cpp: #79b8ff;
  --badge-js: #e0af68;
  --badge-ts: #59c2ff;
  --badge-lisp: #c594c5;
  --badge-elixir: #c69ae8;
  --badge-crystal: #dddddd;
  --badge-zig: #fdaa5d;
  --badge-kotlin: #b392f0;
  --badge-csharp: #76c976;
  --badge-asm: #b8b8b8;
  --badge-default: #b8b8b8;
}

html[data-theme="ayu"] {
  --main-bg: #0f1419;
  --main-color: #c5c5c5;
  --muted-color: #8a94a0;
  --sidebar-bg: #14191f;
  --sidebar-bg-hover: #1d242c;
  --sidebar-active-bg: #0f1419;
  --border-color: #27303a;
  --code-bg: #191f26;
  --decl-bg: #151b22;
  --decl-border: #29323d;
  --link-color: #39bae6;
  --link-hover: #5ccfe6;
  --search-bg: #14191f;
  --search-border: #2d3640;
  --search-focus: #ffb454;
  --table-stripe: #131920;
  --kbd-bg: #1c2229;
  --kbd-border: #323c47;
  --bar-track: #191f26;
  --bar-fill: #39bae6;
  --bar-fastest: #aad94c;
  --pitfall-bg: #261619;
  --pitfall-border: #f07178;
  --pitfall-text: #f07178;
  --note-bg: #13202c;
  --note-border: #39bae6;

  --badge-rust: #ff8f40;
  --badge-hphp: #d2a6ff;
  --badge-holyc: #ffb454;
  --badge-php: #8f9be0;
  --badge-go: #95e6cb;
  --badge-lua: #59c2ff;
  --badge-python: #aad94c;
  --badge-ruby: #f07178;
  --badge-lolcat: #95e6cb;
  --badge-c: #9da5b4;
  --badge-cpp: #59c2ff;
  --badge-js: #ffee99;
  --badge-ts: #39bae6;
  --badge-lisp: #d2a6ff;
  --badge-elixir: #d2a6ff;
  --badge-crystal: #c5c5c5;
  --badge-zig: #ff8f40;
  --badge-kotlin: #d2a6ff;
  --badge-csharp: #aad94c;
  --badge-asm: #9da5b4;
  --badge-default: #9da5b4;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  font-size: 16px;
  scroll-behavior: smooth;
  scroll-padding-top: 64px;
}

body {
  margin: 0;
  padding: 0;
  background: var(--main-bg);
  color: var(--main-color);
  font-family: "Source Serif 4", Georgia, Cambria, "Times New Roman", serif;
  line-height: 1.58;
  display: flex;
  min-height: 100vh;
}

code,
pre,
kbd,
.mono,
.search-input,
.theme-select,
.sidebar-crate,
.lang-badge,
.status-badge,
.rank-cell,
.num-cell,
.section-toggle {
  font-family: "Source Code Pro", "JetBrains Mono", Consolas, "Liberation Mono", Menlo, monospace;
}

a {
  color: var(--link-color);
  text-decoration: none;
}

a:hover {
  color: var(--link-hover);
  text-decoration: underline;
}

/* Sidebar */
.sidebar {
  width: 230px;
  min-width: 230px;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border-color);
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  padding: 18px 14px 28px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 0.9rem;
}

.sidebar-logo {
  display: block;
  margin-bottom: 18px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-color);
}

.sidebar-crate {
  display: block;
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--main-color);
  letter-spacing: -0.02em;
}

.sidebar-sub {
  display: block;
  font-size: 0.78rem;
  color: var(--muted-color);
  margin-top: 2px;
}

.sidebar-heading {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted-color);
  margin: 16px 0 6px;
  font-weight: 600;
}

.sidebar-nav {
  list-style: none;
  margin: 0;
  padding: 0;
}

.sidebar-nav li {
  margin: 2px 0;
}

.sidebar-nav a {
  display: block;
  padding: 4px 8px;
  border-radius: 3px;
  color: var(--main-color);
  font-size: 0.87rem;
}

.sidebar-nav a:hover {
  background: var(--sidebar-bg-hover);
  text-decoration: none;
}

.sidebar-day-group {
  margin-top: 8px;
}

.sidebar-day-title {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--main-color);
  padding: 3px 8px 1px;
}

.sidebar-subnav {
  list-style: none;
  margin: 0;
  padding: 0 0 0 12px;
}

.sidebar-subnav a {
  font-size: 0.83rem;
  color: var(--link-color);
  padding: 2px 8px;
}

/* Main Content */
.main-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  background: var(--main-bg);
  border-bottom: 1px solid var(--border-color);
  padding: 10px 28px;
  display: flex;
  align-items: center;
  gap: 12px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

.menu-btn {
  display: none;
  background: var(--decl-bg);
  border: 1px solid var(--border-color);
  color: var(--main-color);
  border-radius: 3px;
  padding: 4px 9px;
  cursor: pointer;
  font-size: 0.9rem;
}

.breadcrumb {
  font-size: 0.9rem;
  color: var(--muted-color);
  white-space: nowrap;
}

.breadcrumb strong {
  color: var(--main-color);
  font-weight: 600;
}

.topbar-spacer {
  flex: 1;
}

.search-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.search-input {
  width: 240px;
  padding: 5px 30px 5px 10px;
  font-size: 0.84rem;
  background: var(--search-bg);
  color: var(--main-color);
  border: 1px solid var(--search-border);
  border-radius: 3px;
  outline: none;
}

.search-input:focus {
  border-color: var(--search-focus);
}

.search-kbd {
  position: absolute;
  right: 7px;
  font-size: 0.72rem;
  padding: 0 5px;
  border: 1px solid var(--kbd-border);
  background: var(--kbd-bg);
  color: var(--muted-color);
  border-radius: 3px;
  pointer-events: none;
}

.theme-select {
  padding: 5px 8px;
  font-size: 0.82rem;
  background: var(--decl-bg);
  color: var(--main-color);
  border: 1px solid var(--border-color);
  border-radius: 3px;
  cursor: pointer;
}

main.content {
  max-width: 1040px;
  width: 100%;
  padding: 24px 32px 56px;
}

/* Rustdoc Title & Item Declaration */
.page-header {
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 14px;
  margin-bottom: 22px;
}

.page-header h1 {
  margin: 0 0 6px;
  font-size: 1.75rem;
  font-weight: 600;
  line-height: 1.25;
}

.crate-tag {
  font-family: "Source Code Pro", monospace;
  color: var(--badge-rust);
  font-weight: 600;
}

.meta-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  font-size: 0.88rem;
  color: var(--muted-color);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

.item-decl {
  background: var(--decl-bg);
  border: 1px solid var(--decl-border);
  border-radius: 3px;
  padding: 10px 14px;
  font-size: 0.86rem;
  margin: 14px 0 24px;
  overflow-x: auto;
}

.doc-section {
  margin-bottom: 30px;
}

.section-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 5px;
  margin: 0 0 12px;
}

.section-header h2 {
  margin: 0;
  font-size: 1.28rem;
  font-weight: 600;
}

.anchor {
  color: var(--muted-color);
  font-size: 0.9rem;
  margin-left: 6px;
  opacity: 0.65;
}

.anchor:hover {
  opacity: 1;
}

.section-toggle {
  background: transparent;
  border: 1px solid var(--border-color);
  color: var(--muted-color);
  border-radius: 3px;
  padding: 1px 7px;
  font-size: 0.78rem;
  cursor: pointer;
}

.section-toggle:hover {
  color: var(--main-color);
}

.puzzle-card.collapsed .section-body {
  display: none;
}

/* Tables */
.table-wrap {
  overflow-x: auto;
}

table.bench-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
  margin-bottom: 6px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

table.bench-table th,
table.bench-table td {
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-color);
  text-align: left;
  vertical-align: middle;
}

table.bench-table thead th {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted-color);
  font-weight: 600;
  background: var(--decl-bg);
}

table.bench-table tbody tr:nth-child(even) {
  background: var(--table-stripe);
}

.num-cell,
.rank-cell {
  white-space: nowrap;
  font-size: 0.85rem;
}

.rank-cell {
  width: 44px;
  color: var(--muted-color);
}

.rank-1 {
  color: var(--bar-fastest);
  font-weight: 700;
}

.lang-badge {
  font-size: 0.82rem;
  font-weight: 600;
}

.badge-rust { color: var(--badge-rust); }
.badge-hphp { color: var(--badge-hphp); }
.badge-holyc { color: var(--badge-holyc); }
.badge-php { color: var(--badge-php); }
.badge-go { color: var(--badge-go); }
.badge-lua { color: var(--badge-lua); }
.badge-python { color: var(--badge-python); }
.badge-ruby { color: var(--badge-ruby); }
.badge-lolcat { color: var(--badge-lolcat); }
.badge-c { color: var(--badge-c); }
.badge-cpp { color: var(--badge-cpp); }
.badge-js { color: var(--badge-js); }
.badge-ts { color: var(--badge-ts); }
.badge-lisp { color: var(--badge-lisp); }
.badge-elixir { color: var(--badge-elixir); }
.badge-crystal { color: var(--badge-crystal); }
.badge-zig { color: var(--badge-zig); }
.badge-kotlin { color: var(--badge-kotlin); }
.badge-csharp { color: var(--badge-csharp); }
.badge-asm { color: var(--badge-asm); }
.badge-default { color: var(--badge-default); }

/* Relative Speed Bar */
.rel-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 155px;
}

.rel-text {
  font-size: 0.83rem;
  min-width: 68px;
}

.rel-bar-track {
  flex: 1;
  height: 7px;
  background: var(--bar-track);
  border-radius: 2px;
  overflow: hidden;
  min-width: 60px;
}

.rel-bar-fill {
  height: 100%;
  background: var(--bar-fill);
  border-radius: 2px;
}

.rel-bar-fill.fastest {
  background: var(--bar-fastest);
}

.out-code {
  background: var(--code-bg);
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 0.82rem;
}

/* Disqualified & Error Rows */
tr.row-disqualified {
  background: var(--pitfall-bg) !important;
}

tr.row-disqualified .contestant-name {
  text-decoration: line-through;
  color: var(--muted-color);
}

.status-badge {
  display: inline-block;
  font-size: 0.78rem;
  padding: 2px 7px;
  border-radius: 3px;
  border: 1px solid var(--pitfall-border);
  color: var(--pitfall-text);
  background: var(--pitfall-bg);
  font-weight: 600;
}

.env-list {
  list-style: none;
  padding: 0;
  margin: 8px 0 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
  gap: 6px 16px;
  font-size: 0.86rem;
}

.env-list li {
  background: var(--decl-bg);
  border: 1px solid var(--decl-border);
  border-radius: 3px;
  padding: 6px 10px;
}

.site-footer {
  margin-top: 32px;
  padding-top: 14px;
  border-top: 1px solid var(--border-color);
  font-size: 0.84rem;
  color: var(--muted-color);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}

.hidden-by-filter {
  display: none !important;
}

@media (max-width: 860px) {
  .sidebar {
    position: fixed;
    left: -250px;
    z-index: 40;
    transition: left 0.16s ease;
  }
  .sidebar.open {
    left: 0;
  }
  .menu-btn {
    display: inline-block;
  }
  .topbar {
    padding: 10px 14px;
  }
  .search-input {
    width: 150px;
  }
  main.content {
    padding: 18px 14px 42px;
  }
}
"""


def render_js() -> str:
    return """/* aoc2026_bench — Rustdoc theme switcher, filter, collapse & local timestamps */
(function () {
  var THEME_KEY = "aoc2026_bench_theme";
  var htmlEl = document.documentElement;
  var themeSelect = document.getElementById("theme-select");

  function applyTheme(theme) {
    if (theme !== "light" && theme !== "dark" && theme !== "ayu") {
      theme = "light";
    }
    htmlEl.setAttribute("data-theme", theme);
    if (themeSelect) {
      themeSelect.value = theme;
    }
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (_) {}
  }

  try {
    var saved = localStorage.getItem(THEME_KEY);
    if (saved) applyTheme(saved);
  } catch (_) {}

  if (themeSelect) {
    themeSelect.addEventListener("change", function (e) {
      applyTheme(e.target.value);
    });
  }

  // Mobile sidebar drawer
  var menuBtn = document.getElementById("menu-btn");
  var sidebar = document.getElementById("sidebar");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });
    sidebar.addEventListener("click", function (e) {
      if (e.target.tagName === "A") {
        sidebar.classList.remove("open");
      }
    });
  }

  // Collapsible puzzle sections
  document.querySelectorAll(".section-toggle").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var card = btn.closest(".puzzle-card");
      if (!card) return;
      var collapsed = card.classList.toggle("collapsed");
      btn.textContent = collapsed ? "[+]" : "[-]";
      btn.setAttribute("aria-expanded", String(!collapsed));
    });
  });

  // Live filter (press '/' to focus)
  var searchInput = document.getElementById("filter-input");
  if (searchInput) {
    document.addEventListener("keydown", function (e) {
      if (
        e.key === "/" &&
        document.activeElement !== searchInput &&
        !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)
      ) {
        e.preventDefault();
        searchInput.focus();
      } else if (e.key === "Escape" && document.activeElement === searchInput) {
        searchInput.value = "";
        searchInput.dispatchEvent(new Event("input"));
        searchInput.blur();
      }
    });

    searchInput.addEventListener("input", function () {
      var q = searchInput.value.trim().toLowerCase();
      document.querySelectorAll(".puzzle-card").forEach(function (card) {
        var cardText = (card.getAttribute("data-search") || "").toLowerCase();
        var rows = card.querySelectorAll("tbody tr");
        var anyVisible = false;

        if (!q || cardText.indexOf(q) !== -1) {
          rows.forEach(function (tr) {
            tr.classList.remove("hidden-by-filter");
          });
          anyVisible = true;
        } else {
          rows.forEach(function (tr) {
            var rText = tr.textContent.toLowerCase();
            if (rText.indexOf(q) !== -1) {
              tr.classList.remove("hidden-by-filter");
              anyVisible = true;
            } else {
              tr.classList.add("hidden-by-filter");
            }
          });
        }

        if (anyVisible) {
          card.classList.remove("hidden-by-filter");
        } else {
          card.classList.add("hidden-by-filter");
        }
      });
    });
  }

  // Format UTC timestamp in user's local timezone
  var timeEl = document.getElementById("generated-at");
  if (timeEl) {
    var iso = timeEl.getAttribute("data-iso");
    if (iso) {
      var d = new Date(iso);
      if (!isNaN(d.getTime())) {
        timeEl.title = "Local: " + d.toLocaleString();
        timeEl.textContent = iso + " (" + d.toLocaleString() + ")";
      }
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

    # Group puzzles by day for sidebar navigation
    days_nav: dict[int, list[int]] = defaultdict(list)
    for p in puzzles:
        days_nav[p["day"]].append(p["part"])

    sidebar_days_html: list[str] = []
    for day in sorted(days_nav.keys()):
        parts_links = "".join(
            f'<li><a href="#day-{day}-part-{part}">Part {part}</a></li>'
            for part in sorted(days_nav[day])
        )
        sidebar_days_html.append(
            f'<div class="sidebar-day-group">'
            f'<div class="sidebar-day-title">Day {day}</div>'
            f'<ul class="sidebar-subnav">{parts_links}</ul>'
            f"</div>"
        )

    standings_rows_html: list[str] = []
    for idx, row in enumerate(standings, start=1):
        geo_str = f"{row['geo_mean']:.2f}x" if row["geo_mean"] != float("inf") else "—"
        commit_link = (
            f'<a class="mono" href="{esc(repo_commit_url(row["url"], row["full_sha"]))}" '
            f'target="_blank" rel="noopener">{esc(row["sha"])}</a>'
            if row["url"]
            else "—"
        )
        standings_rows_html.append(
            f"<tr>"
            f'<td class="rank-cell {"rank-1" if idx == 1 else ""}">#{idx}</td>'
            f"<td><strong>{esc(row['name'])}</strong></td>"
            f'<td class="num-cell">{row["wins"]}</td>'
            f'<td class="num-cell">{row["ranked"]}</td>'
            f'<td class="num-cell">{row["disqualified"]}</td>'
            f'<td class="num-cell">{esc(geo_str)}</td>'
            f"<td>{commit_link}</td>"
            f"</tr>"
        )

    puzzles_html: list[str] = []
    for p in puzzles:
        day = p["day"]
        part = p["part"]
        sec_id = f"day-{day}-part-{part}"
        entries = p.get("entries", [])
        ranked = [e for e in entries if e.get("status") == "ranked"]
        max_rel = max((e.get("relative", 1.0) for e in ranked), default=1.0)

        rows_html: list[str] = []
        for e in entries:
            status = e.get("status")
            label = e.get("label", "")
            lang = e.get("language", "")
            badge_cls = lang_badge_class(lang)

            if status == "ranked":
                rank = e.get("rank", 0)
                rel = e.get("relative", 1.0)
                mean_s = fmt_time(e["mean"])
                std_s = fmt_time(e.get("stddev", 0.0))
                min_s = fmt_time(e["min"])
                max_s = fmt_time(e["max"])
                rel_label = "1.00x" if rel == 1.0 else f"{rel:.2f}x"
                # Width proportional to relative speed (fastest = 100%, slower = smaller bar on log/inverse scale)
                bar_pct = max(6.0, min(100.0, (1.0 / rel) * 100.0)) if rel > 0 else 100.0
                fastest_cls = " fastest" if rank == 1 else ""
                out_str = e.get("output", "")
                if len(out_str) > 36:
                    out_str = out_str[:33] + "..."
                rows_html.append(
                    f"<tr>"
                    f'<td class="rank-cell {"rank-1" if rank == 1 else ""}">#{rank}</td>'
                    f'<td class="contestant-name"><strong>{esc(label)}</strong></td>'
                    f'<td><span class="lang-badge {badge_cls}">{esc(lang)}</span></td>'
                    f'<td class="num-cell">{esc(mean_s)} &plusmn; {esc(std_s)}</td>'
                    f'<td class="num-cell">{esc(min_s)}</td>'
                    f'<td class="num-cell">{esc(max_s)}</td>'
                    f'<td><div class="rel-wrap"><span class="rel-text num-cell">{esc(rel_label)}</span>'
                    f'<div class="rel-bar-track"><div class="rel-bar-fill{fastest_cls}" style="width:{bar_pct:.1f}%"></div></div>'
                    f"</div></td>"
                    f'<td><code class="out-code">{esc(out_str) if out_str else "—"}</code></td>'
                    f"</tr>"
                )
            elif status == "disqualified":
                reason = e.get("reason", "Disqualified")
                rows_html.append(
                    f'<tr class="row-disqualified">'
                    f'<td class="rank-cell">DQ</td>'
                    f'<td class="contestant-name">{esc(label)}</td>'
                    f'<td><span class="lang-badge {badge_cls}">{esc(lang)}</span></td>'
                    f'<td class="num-cell">—</td>'
                    f'<td class="num-cell">—</td>'
                    f'<td class="num-cell">—</td>'
                    f'<td><span class="status-badge">Disqualified ({esc(reason)})</span></td>'
                    f'<td><span class="mono">—</span></td>'
                    f"</tr>"
                )
            else:
                reason = e.get("reason", "Failed")
                rows_html.append(
                    f'<tr class="row-disqualified">'
                    f'<td class="rank-cell">ERR</td>'
                    f'<td class="contestant-name">{esc(label)}</td>'
                    f'<td><span class="lang-badge {badge_cls}">{esc(lang)}</span></td>'
                    f'<td class="num-cell">—</td>'
                    f'<td class="num-cell">—</td>'
                    f'<td class="num-cell">—</td>'
                    f'<td><span class="status-badge">Error ({esc(reason)})</span></td>'
                    f'<td><span class="mono">—</span></td>'
                    f"</tr>"
                )

        puzzles_html.append(
            f'<section id="{sec_id}" class="doc-section puzzle-card" data-search="day {day} part {part} d{day}p{part}">'
            f'<div class="section-header">'
            f'<h2>Day {day} &mdash; Part {part}<a class="anchor" href="#{sec_id}">&sect;</a></h2>'
            f'<button type="button" class="section-toggle" aria-expanded="true">[-]</button>'
            f"</div>"
            f'<div class="section-body table-wrap">'
            f'<table class="bench-table">'
            f"<thead><tr>"
            f"<th>Rank</th><th>Contestant</th><th>Language</th><th>Mean &plusmn; &sigma;</th>"
            f"<th>Min</th><th>Max</th><th>Relative</th><th>Output</th>"
            f"</tr></thead>"
            f"<tbody>{''.join(rows_html)}</tbody>"
            f"</table>"
            f"</div>"
            f"</section>"
        )

    repo_rows_html: list[str] = []
    for key, info in repos.items():
        web_url = repo_web_url(info["url"])
        commit_url = repo_commit_url(info["url"], info.get("full_sha", info["sha"]))
        repo_rows_html.append(
            f"<tr>"
            f"<td><strong>{esc(info['name'])}</strong></td>"
            f'<td><a class="mono" href="{esc(web_url)}" target="_blank" rel="noopener">{esc(web_url)}</a></td>'
            f'<td><a class="mono" href="{esc(commit_url)}" target="_blank" rel="noopener">{esc(info["sha"])}</a></td>'
            f'<td class="num-cell">{esc(info.get("commit_date", ""))}</td>'
            f"<td>{esc(info.get('commit_message', ''))}</td>"
            f"</tr>"
        )

    toolchains = env.get("toolchains", {})
    toolchain_items = "".join(
        f'<li><code class="mono">{esc(k)}</code>: {esc(v)}</li>'
        for k, v in toolchains.items()
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>aoc2026_bench — Hyperfine Leaderboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Source+Code+Pro:wght@400;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="rustdoc.css" />
</head>
<body>
  <aside id="sidebar" class="sidebar">
    <a class="sidebar-logo" href="#overview">
      <span class="sidebar-crate">aoc2026_bench</span>
      <span class="sidebar-sub">AoC 2026 &middot; Hyperfine</span>
    </a>
    <div class="sidebar-heading">Sections</div>
    <ul class="sidebar-nav">
      <li><a href="#overview">Overview</a></li>
      <li><a href="#standings">Overall Standings</a></li>
      <li><a href="#repositories">Repositories</a></li>
      <li><a href="#environment">Environment</a></li>
    </ul>
    <div class="sidebar-heading">Puzzles</div>
    {''.join(sidebar_days_html)}
  </aside>

  <div class="main-wrap">
    <header class="topbar">
      <button id="menu-btn" class="menu-btn" type="button" aria-label="Toggle navigation">&#9776;</button>
      <div class="breadcrumb"><strong>aoc2026_bench</strong> :: leaderboard</div>
      <div class="topbar-spacer"></div>
      <div class="search-wrap">
        <input id="filter-input" class="search-input" type="search" placeholder="Filter day, name, lang..." aria-label="Filter benchmarks" />
        <span class="search-kbd">/</span>
      </div>
      <select id="theme-select" class="theme-select" aria-label="Color theme">
        <option value="light">Light</option>
        <option value="dark">Dark</option>
        <option value="ayu">Ayu</option>
      </select>
    </header>

    <main class="content">
      <header id="overview" class="page-header">
        <h1>Benchmark Leaderboard <span class="crate-tag">aoc2026_bench</span></h1>
        <div class="meta-strip">
          <span><strong>Updated:</strong> <span id="generated-at" class="mono" data-iso="{esc(generated_at)}">{esc(generated_at)}</span></span>
          <span><strong>Puzzles:</strong> {len(puzzles)}</span>
          <span><strong>Contestants:</strong> {len(repos)}</span>
          <span><strong>Schedule:</strong> every 30 min on new commits</span>
        </div>
      </header>

      <div class="item-decl">
        hyperfine --warmup 5 --min-runs 20 &nbsp;//&nbsp; CPU: {esc(env.get("cpu", "unknown"))} &nbsp;|&nbsp; {esc(env.get("os", "Linux"))} ({esc(env.get("kernel", ""))})
      </div>

      <section id="standings" class="doc-section">
        <div class="section-header">
          <h2>Overall Standings<a class="anchor" href="#standings">&sect;</a></h2>
        </div>
        <div class="table-wrap">
          <table class="bench-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Contestant</th>
                <th>1st Places</th>
                <th>Puzzles Ranked</th>
                <th>Disqualified</th>
                <th>Avg Relative Speed</th>
                <th>Latest Commit</th>
              </tr>
            </thead>
            <tbody>
              {''.join(standings_rows_html)}
            </tbody>
          </table>
        </div>
      </section>

      {''.join(puzzles_html)}

      <section id="repositories" class="doc-section">
        <div class="section-header">
          <h2>Repositories<a class="anchor" href="#repositories">&sect;</a></h2>
        </div>
        <div class="table-wrap">
          <table class="bench-table">
            <thead>
              <tr>
                <th>Contestant</th>
                <th>Repository</th>
                <th>Commit</th>
                <th>Date</th>
                <th>Last Commit Message</th>
              </tr>
            </thead>
            <tbody>
              {''.join(repo_rows_html)}
            </tbody>
          </table>
        </div>
      </section>

      <section id="environment" class="doc-section">
        <div class="section-header">
          <h2>Environment &amp; Toolchains<a class="anchor" href="#environment">&sect;</a></h2>
        </div>
        <ul class="env-list">
          <li><code class="mono">cpu</code>: {esc(env.get("cpu", "unknown"))}</li>
          <li><code class="mono">kernel</code>: {esc(env.get("os", ""))} {esc(env.get("kernel", ""))}</li>
          {toolchain_items}
        </ul>
      </section>

      <footer class="site-footer">
        Built with Hyperfine &amp; Python &middot; Raw data: <a href="data.json" class="mono">data.json</a> &middot; Checked every 30 minutes via GitHub Actions.
      </footer>
    </main>
  </div>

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

    print(f"[site] Generated static rustdoc leaderboard in {DIST_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
