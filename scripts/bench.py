#!/usr/bin/env python3
"""AoC 2026 Hyperfine Benchmarking Orchestrator (runs inside WSL2 Debian)."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent.parent
CONFIG_PATH = WORKSPACE / "benchmarks.json"
REPOS_DIR = WORKSPACE / "repos"
RESULTS_DIR = WORKSPACE / "results"
CACHE_ROOT = Path.home() / ".cache" / "aoc2026-bench"


def run_cmd(
    cmd: list[str],
    cwd: Path | None = None,
    capture: bool = False,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=capture,
        check=check,
    )


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def sync_repos(repos_cfg: dict[str, Any], update: bool) -> dict[str, dict[str, str]]:
    """Clone missing repos or pull updates, and collect commit SHAs."""
    REPOS_DIR.mkdir(parents=True, exist_ok=True)
    repo_info: dict[str, dict[str, str]] = {}

    for key, cfg in repos_cfg.items():
        repo_path = REPOS_DIR / cfg["dir"]
        if not (repo_path / ".git").exists():
            print(f"[repo] Cloning {cfg['name']} ({cfg['url']})...")
            run_cmd(
                [
                    "git",
                    "clone",
                    "-c",
                    "core.autocrlf=false",
                    cfg["url"],
                    str(repo_path),
                ]
            )
        elif update:
            print(f"[repo] Updating {cfg['name']}...")
            run_cmd(["git", "-C", str(repo_path), "pull", "--ff-only"])

        sha = run_cmd(
            ["git", "-C", str(repo_path), "rev-parse", "--short", "HEAD"],
            capture=True,
        ).stdout.strip()
        full_sha = run_cmd(
            ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
            capture=True,
        ).stdout.strip()
        commit_date = run_cmd(
            ["git", "-C", str(repo_path), "log", "-1", "--format=%cs"],
            capture=True,
        ).stdout.strip()
        commit_message = run_cmd(
            ["git", "-C", str(repo_path), "log", "-1", "--format=%s"],
            capture=True,
        ).stdout.strip()

        repo_info[key] = {
            "name": cfg["name"],
            "url": cfg["url"],
            "path": str(repo_path),
            "sha": sha,
            "full_sha": full_sha,
            "commit_date": commit_date,
            "commit_message": commit_message,
        }

    return repo_info


def detect_cwd_collisions(entries: list[dict[str, Any]], repo_info: dict[str, Any]) -> bool:
    """Return True if two entries in the same puzzle write different content to the same relative cwd_files dst."""
    seen: dict[str, str] = {}
    for entry in entries:
        build = entry["build"]
        default_repo = Path(repo_info[entry["contestant"]]["path"])
        for cf in build.get("cwd_files", []):
            dst_rel = Path(cf["dst"]).as_posix()
            src_repo = Path(repo_info[cf["repo"]]["path"]) if "repo" in cf else default_repo
            src_path = src_repo / cf["src"]
            if not src_path.exists():
                continue
            digest = file_sha256(src_path)
            if dst_rel in seen and seen[dst_rel] != digest:
                return True
            seen[dst_rel] = digest
    return False


def stage_cwd_files(
    cwd_files: list[dict[str, str]],
    repo_path: Path,
    target_dir: Path,
    repo_info: dict[str, Any] | None = None,
) -> None:
    for cf in cwd_files:
        src_repo = (
            Path(repo_info[cf["repo"]]["path"])
            if repo_info and "repo" in cf
            else repo_path
        )
        src = src_repo / cf["src"]
        if not src.exists():
            raise FileNotFoundError(f"Missing input file: {src}")
        dst = target_dir / cf["dst"]
        copy_file(src, dst)


def rewrite_windows_paths(
    source_text: str, win_prefix: str, linux_data_dir: Path
) -> str:
    """Rewrite hardcoded Windows paths like C:\\AdventOfCode26\\Day1\\list.txt to Linux staged paths."""
    escaped_double = win_prefix.replace("\\", r"\\\\")
    escaped_single = win_prefix.replace("\\", r"\\")
    pattern = re.compile(
        rf'(?:{escaped_double}|{escaped_single})([A-Za-z0-9_.\-/\\]+)',
        flags=re.IGNORECASE,
    )

    def _repl(match: re.Match[str]) -> str:
        rel = match.group(1).replace("\\", "/")
        return f"{linux_data_dir.as_posix().rstrip('/')}/{rel.lstrip('/')}"

    return pattern.sub(_repl, source_text)


def _stage_extra_args(
    build: dict[str, Any], repo_path: Path, contestant: str, entry_run_dir: Path
) -> list[str]:
    extra: list[str] = []
    if "arg_file" in build:
        arg_src = repo_path / build["arg_file"]
        if not arg_src.exists():
            raise FileNotFoundError(f"Missing arg_file: {arg_src}")
        arg_dst = entry_run_dir / f"{contestant}_{Path(build['arg_file']).name}"
        copy_file(arg_src, arg_dst)
        extra.append(str(arg_dst))
    for a in build.get("args", []):
        extra.append(str(a))
    return extra


_INTERPRETED_SPECS: dict[str, tuple[list[str], str]] = {
    "lua_copy": (["lua5.4"], ".lua"),
    "ruby_copy": (["ruby"], ".rb"),
    "lolcode_copy": (["lci"], ".lol"),
    "php_copy": (["php"], ".php"),
    "lisp_copy": (["sbcl", "--script"], ".lisp"),
    "elixir_copy": (["elixir"], ".exs"),
}


def build_and_stage_entry(
    entry: dict[str, Any],
    repo_info: dict[str, Any],
    entry_run_dir: Path,
    rebuild: bool,
    skip_build: bool,
) -> list[str]:
    """Build (if compiled) and stage files for a single entry, returning the argv list to execute."""
    day = entry["day"]
    part = entry["part"]
    contestant = entry["contestant"]
    repo_path = Path(repo_info[contestant]["path"])
    build = entry["build"]
    btype = build["type"]

    entry_run_dir.mkdir(parents=True, exist_ok=True)
    bin_dir = CACHE_ROOT / "bin" / f"d{day}_p{part}"
    bin_dir.mkdir(parents=True, exist_ok=True)

    # Always stage required CWD files
    stage_cwd_files(build.get("cwd_files", []), repo_path, entry_run_dir, repo_info)
    extra_args = _stage_extra_args(build, repo_path, contestant, entry_run_dir)

    if btype == "python_copy":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing Python source: {src}")

        data_dir = entry_run_dir / f"{contestant}_data"
        for inp in build.get("inputs", []):
            inp_src = repo_path / inp
            if not inp_src.exists():
                raise FileNotFoundError(f"Missing Python input: {inp_src}")
            copy_file(inp_src, data_dir / inp)

        py_dst = entry_run_dir / f"{contestant}_d{day}_p{part}.py"
        text = src.read_text(encoding="utf-8")
        if "rewrite_win_prefix" in build:
            text = rewrite_windows_paths(text, build["rewrite_win_prefix"], data_dir)
        py_dst.write_text(text, encoding="utf-8")
        return ["python3", str(py_dst), *extra_args]

    if btype in _INTERPRETED_SPECS:
        runner_cmd, default_ext = _INTERPRETED_SPECS[btype]
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source for {btype}: {src}")
        ext = src.suffix or default_ext
        dst = entry_run_dir / f"{contestant}_d{day}_p{part}{ext}"
        copy_file(src, dst)
        return [*runner_cmd, str(dst), *extra_args]

    if btype in ("js_copy", "ts_copy"):
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source for {btype}: {src}")
        default_runtime = "node" if btype == "js_copy" else "bun"
        runtime = build.get("runtime", default_runtime)
        dst = entry_run_dir / f"{contestant}_d{day}_p{part}{src.suffix}"
        copy_file(src, dst)
        return [runtime, str(dst), *extra_args]

    if btype == "go_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing Go source: {src}")
        bin_path = bin_dir / f"{contestant}_go"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] Go: {entry['label']} (Day {day} Part {part})")
            run_cmd(["go", "build", "-o", str(bin_path), str(src)], cwd=src.parent)
        return [str(bin_path), *extra_args]

    if btype == "c_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing C source: {src}")
        bin_path = bin_dir / f"{contestant}_c"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] C: {entry['label']} (Day {day} Part {part})")
            flags = build.get("flags", [])
            run_cmd(["gcc", "-O3", "-march=native", *flags, str(src), "-o", str(bin_path), "-lm"])
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "cpp_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing C++ source: {src}")
        bin_path = bin_dir / f"{contestant}_cpp"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] C++: {entry['label']} (Day {day} Part {part})")
            flags = build.get("flags", [])
            run_cmd(["g++", "-O3", "-std=c++23", "-march=native", *flags, str(src), "-o", str(bin_path)])
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "holyc_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing HolyC source: {src}")
        bin_path = bin_dir / f"{contestant}_holyc"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] HolyC: {entry['label']} (Day {day} Part {part})")
            flags = build.get("flags", [])
            run_cmd(["hcc", "-O", *flags, str(src), "-o", str(bin_path)], cwd=src.parent)
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "crystal_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing Crystal source: {src}")
        bin_path = bin_dir / f"{contestant}_crystal"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] Crystal: {entry['label']} (Day {day} Part {part})")
            flags = build.get("flags", [])
            run_cmd(["crystal", "build", "--release", *flags, "-o", str(bin_path), str(src)], cwd=src.parent)
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "zig_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing Zig source: {src}")
        bin_path = bin_dir / f"{contestant}_zig"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] Zig: {entry['label']} (Day {day} Part {part})")
            flags = build.get("flags", [])
            run_cmd(["zig", "build-exe", "-OReleaseFast", *flags, f"-femit-bin={bin_path}", str(src)], cwd=src.parent)
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "java_build":
        classes_dir = bin_dir / f"{contestant}_java"
        if "source_dir" in build:
            src_dir = repo_path / build["source_dir"]
            if not src_dir.exists():
                raise FileNotFoundError(f"Missing Java source_dir: {src_dir}")
            sources = sorted(src_dir.rglob("*.java"))
            if not sources:
                raise FileNotFoundError(f"No .java files found in {src_dir}")
            default_main = "Main"
            compile_cwd = src_dir
        else:
            src = repo_path / build["source"]
            if not src.exists():
                raise FileNotFoundError(f"Missing Java source: {src}")
            sources = [src]
            default_main = src.stem
            compile_cwd = src.parent

        main_class = build.get("main_class", default_main)
        marker = classes_dir / ".built"
        if not skip_build and (rebuild or not marker.exists()):
            print(f"[build] Java: {entry['label']} (Day {day} Part {part})")
            if classes_dir.exists():
                shutil.rmtree(classes_dir)
            classes_dir.mkdir(parents=True, exist_ok=True)
            flags = build.get("flags", [])
            run_cmd(
                ["javac", *flags, "-d", str(classes_dir), *(str(s) for s in sources)],
                cwd=compile_cwd,
            )
            marker.write_text("ok\n", encoding="utf-8")
        return ["java", "-cp", str(classes_dir), main_class, *extra_args]

    if btype == "kotlin_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing Kotlin source: {src}")
        jar_path = bin_dir / f"{contestant}_kotlin.jar"
        if not skip_build and (rebuild or not jar_path.exists()):
            print(f"[build] Kotlin: {entry['label']} (Day {day} Part {part})")
            run_cmd(["kotlinc", str(src), "-include-runtime", "-d", str(jar_path)], cwd=src.parent)
        return ["java", "-jar", str(jar_path), *extra_args]

    if btype == "dotnet_release":
        proj = repo_path / build["project"]
        if not proj.exists():
            raise FileNotFoundError(f"Missing .NET project/dir: {proj}")
        out_dir = bin_dir / f"{contestant}_dotnet"
        dll_name = build.get("assembly_name")
        if not dll_name:
            csproj = proj if proj.is_file() else next(proj.glob("*.csproj"), None)
            if csproj is None:
                raise FileNotFoundError(f"No .csproj found in {proj}")
            dll_name = csproj.stem
        dll_path = out_dir / f"{dll_name}.dll"
        if not skip_build and (rebuild or not dll_path.exists()):
            print(f"[build] C# (.NET): {entry['label']} (Day {day} Part {part})")
            run_cmd(["dotnet", "build", str(proj), "-c", "Release", "-o", str(out_dir)])
        return ["dotnet", str(dll_path), *extra_args]

    if btype == "cargo_release":
        manifest_dir = repo_path / build["manifest_dir"]
        manifest_path = manifest_dir / "Cargo.toml"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Missing Cargo.toml: {manifest_path}")
        target_dir = CACHE_ROOT / "cargo-target" / f"{contestant}_d{day}_p{part}"
        built_bin = target_dir / "release" / build["bin_name"]
        bin_path = bin_dir / f"{contestant}_rust"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] Rust (release): {entry['label']} (Day {day} Part {part})")
            run_cmd(
                [
                    "cargo",
                    "build",
                    "--release",
                    "--manifest-path",
                    str(manifest_path),
                    "--target-dir",
                    str(target_dir),
                ]
            )
            copy_file(built_bin, bin_path)
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "nasm_elf64":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing ASM source: {src}")
        obj_dir = CACHE_ROOT / "obj" / f"d{day}_p{part}"
        obj_dir.mkdir(parents=True, exist_ok=True)
        obj_path = obj_dir / f"{contestant}.o"
        bin_path = bin_dir / f"{contestant}_asm"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] NASM ELF64: {entry['label']} (Day {day} Part {part})")
            run_cmd(["nasm", "-f", "elf64", str(src), "-o", str(obj_path)])
            run_cmd(["ld", str(obj_path), "-o", str(bin_path)])
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "hphp_wrapper":
        proj_src = repo_path / build.get("project_dir", ".")
        proj_stage = CACHE_ROOT / "hphp-build" / f"{contestant}_d{day}_p{part}"
        bin_path = bin_dir / f"{contestant}_hphp"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] HolyPHP: {entry['label']} (Day {day} Part {part})")
            if proj_stage.exists():
                shutil.rmtree(proj_stage)
            proj_stage.mkdir(parents=True, exist_ok=True)
            for item in ("hphp.yaml", "hphp.lock"):
                if (proj_src / item).exists():
                    copy_file(proj_src / item, proj_stage / item)
            if (proj_src / "src").exists():
                shutil.copytree(proj_src / "src", proj_stage / "src", dirs_exist_ok=True)
            wrapper_file = proj_stage / "src" / "bench_entry.hphp"
            wrapper_file.write_text(
                f"<?php\nimport '{build['import_name']}';\n{build['call']};\n",
                encoding="utf-8",
            )
            run_cmd(
                ["hphp", "build", str(wrapper_file), "-o", str(bin_path)],
                cwd=proj_stage,
            )
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "custom":
        work_stage = CACHE_ROOT / "custom-build" / f"{contestant}_d{day}_p{part}"
        work_stage.mkdir(parents=True, exist_ok=True)
        marker = work_stage / ".built"
        if not skip_build and (rebuild or not marker.exists()):
            print(f"[build] Custom: {entry['label']} (Day {day} Part {part})")
            for cmd_tmpl in build.get("commands", []):
                rendered = cmd_tmpl.format(
                    repo=str(repo_path),
                    stage=str(entry_run_dir),
                    bin_dir=str(bin_dir),
                    work=str(work_stage),
                )
                run_cmd(["bash", "-lc", rendered], cwd=work_stage)
            marker.write_text("ok\n", encoding="utf-8")
        run_str = build["run_cmd"].format(
            repo=str(repo_path),
            stage=str(entry_run_dir),
            bin_dir=str(bin_dir),
            work=str(work_stage),
        )
        return shlex.split(run_str)

    raise ValueError(f"Unsupported build type: {btype}")


def verify_entry(label: str, argv: list[str], cwd: Path) -> tuple[bool, str, str]:
    """Run entry once to verify exit code 0 and non-empty stdout."""
    proc = subprocess.run(
        argv,
        cwd=str(cwd),
        text=True,
        capture_output=True,
        timeout=60,
    )
    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    ok = proc.returncode == 0 and len(stdout) > 0
    return ok, stdout, stderr


def get_tool_versions() -> dict[str, str]:
    checks = {
        "hyperfine": ["hyperfine", "--version"],
        "python3": ["python3", "--version"],
        "ruby": ["ruby", "-v"],
        "lci": ["lci", "-v"],
        "gcc": ["gcc", "--version"],
        "g++": ["g++", "--version"],
        "php": ["php", "-v"],
        "hphp": ["hphp", "version"],
        "lua5.4": ["lua5.4", "-v"],
        "hcc": ["hcc", "--version"],
        "nasm": ["nasm", "-v"],
        "go": ["go", "version"],
        "node": ["node", "-v"],
        "bun": ["bun", "--version"],
        "sbcl": ["sbcl", "--version"],
        "elixir": ["elixir", "--version"],
        "crystal": ["crystal", "-v"],
        "rustc": ["rustc", "--version"],
        "zig": ["zig", "version"],
        "java": ["java", "-version"],
        "javac": ["javac", "-version"],
        "kotlinc": ["kotlinc", "-version"],
        "dotnet": ["dotnet", "--version"],
    }
    versions: dict[str, str] = {}
    for name, cmd in checks.items():
        try:
            res = run_cmd(cmd, capture=True, check=False)
            raw = (res.stdout or res.stderr or "").strip().splitlines()
            if name == "elixir":
                # elixir --version outputs Erlang/OTP on line 1 and Elixir x.y.z on line 3
                elx = [ln.strip() for ln in raw if ln.strip().startswith("Elixir")]
                versions[name] = elx[0] if elx else (raw[0] if raw else "unknown")
            else:
                versions[name] = raw[0] if raw else "unknown"
        except FileNotFoundError:
            versions[name] = "not installed"
    return versions


def get_cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def get_os_pretty_name() -> str:
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.platform()


def get_memory_gib() -> str:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return f"{kb / (1024 * 1024):.1f} GiB"
    except (OSError, ValueError, IndexError):
        pass
    return "unknown"


def get_runner_name() -> str:
    return "GitHub Actions" if os.environ.get("GITHUB_ACTIONS") == "true" else "Local"


def fmt_time(seconds: float) -> str:
    ms = seconds * 1000.0
    if ms < 1.0:
        return f"{seconds * 1_000_000.0:.1f} µs"
    if ms < 1000.0:
        return f"{ms:.2f} ms"
    return f"{seconds:.3f} s"


def strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def load_verified_outputs() -> dict[tuple[int, int, str], str]:
    outputs_path = RESULTS_DIR / "outputs.json"
    if not outputs_path.exists():
        return {}
    raw = json.loads(outputs_path.read_text(encoding="utf-8"))
    loaded: dict[tuple[int, int, str], str] = {}
    for k, v in raw.items():
        day_s, part_s, label = k.split(":", 2)
        loaded[(int(day_s), int(part_s), label)] = v
    return loaded


def save_verified_outputs(verified_outputs: dict[tuple[int, int, str], str]) -> None:
    outputs_path = RESULTS_DIR / "outputs.json"
    serialized = {
        f"{day}:{part}:{label}": val
        for (day, part, label), val in sorted(verified_outputs.items())
    }
    outputs_path.write_text(json.dumps(serialized, indent=2) + "\n", encoding="utf-8")


def generate_summary(
    config: dict[str, Any],
    repo_info: dict[str, dict[str, str]],
    verified_outputs: dict[tuple[int, int, str], str],
) -> None:
    """Build results/SUMMARY.md from all per-puzzle Hyperfine JSON exports."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    versions = get_tool_versions()
    runner = get_runner_name()
    os_name = get_os_pretty_name()
    cpu = get_cpu_model()
    cores = os.cpu_count() or 0
    memory = get_memory_gib()
    kernel = platform.release()
    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Map (day, part, label) -> language/notice and collect disqualified entries per puzzle
    lang_map: dict[tuple[int, int, str], str] = {}
    notice_map: dict[tuple[int, int, str], str] = {}
    disqualified_map: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for p in config["puzzles"]:
        lang_map[(p["day"], p["part"], p["label"])] = p["language"]
        if p.get("notice"):
            notice_map[(p["day"], p["part"], p["label"])] = p["notice"]
        if p.get("disqualified"):
            disqualified_map[(p["day"], p["part"])].append(p)

    lines: list[str] = [
        "# Advent of Code 2026 — Hyperfine Benchmark Summary",
        "",
        "## Environment & Revisions",
        "",
        f"- **Generated:** {now_str}",
        f"- **Environment:** {runner} — {os_name} (`Linux {kernel}`)",
        f"- **CPU:** {cpu} ({cores} vCPU, {memory})",
        "- **Toolchains:** "
        + ", ".join(f"`{k}`: {v}" for k, v in versions.items()),
        "",
        "### Contestant Repositories",
        "",
        "| Contestant | Repository | Commit | Last Commit Date |",
        "|---|---|---|---|",
    ]

    for key, info in repo_info.items():
        lines.append(
            f"| {info['name']} | {info['url']} | `{info['sha']}` | {info['commit_date']} |"
        )

    lines.append("")

    json_files = sorted(
        RESULTS_DIR.glob("day*_part*.json"),
        key=lambda p: tuple(int(x) for x in re.findall(r"\d+", p.stem)),
    )

    if not json_files:
        lines.append("_No benchmark results found yet._")
    else:
        for jf in json_files:
            m = re.match(r"day(\d+)_part(\d+)", jf.stem)
            if not m:
                continue
            day, part = int(m.group(1)), int(m.group(2))
            data = json.loads(jf.read_text(encoding="utf-8"))
            results = data.get("results", [])
            if not results:
                continue

            results_sorted = sorted(results, key=lambda r: r["mean"])
            fastest_mean = results_sorted[0]["mean"]

            lines.extend(
                [
                    f"## Day {day} — Part {part}",
                    "",
                    "| Contestant | Language | Mean ± σ | Min | Max | Relative | Verified Output |",
                    "|---|---|---|---|---|---|---|",
                ]
            )

            for r in results_sorted:
                label = r["command"]
                lang = lang_map.get((day, part, label), "")
                notice = notice_map.get((day, part, label))
                label_display = f"{label} *({notice})*" if notice else label
                mean_s = fmt_time(r["mean"])
                stddev_s = fmt_time(r["stddev"]) if r.get("stddev") is not None else "0.0 µs"
                min_s = fmt_time(r["min"])
                max_s = fmt_time(r["max"])
                ratio = r["mean"] / fastest_mean if fastest_mean > 0 else 1.0
                rel_str = "1.00x (fastest)" if ratio == 1.0 else f"{ratio:.2f}x"
                out_val = verified_outputs.get((day, part, label), "—")
                out_display = strip_ansi(out_val.splitlines()[-1]).strip() if out_val != "—" else "—"
                if len(out_display) > 40:
                    out_display = out_display[:37] + "..."
                lines.append(
                    f"| {label_display} | {lang} | {mean_s} ± {stddev_s} | {min_s} | {max_s} | {rel_str} | `{out_display}` |"
                )

            for dq in disqualified_map.get((day, part), []):
                reason = dq.get("disqualified_reason", "Disqualified")
                lines.append(
                    f"| ~~{dq['label']}~~ | {dq['language']} | — | — | — | **Disqualified** ({reason}) | — |"
                )

            lines.append("")

    summary_path = RESULTS_DIR / "SUMMARY.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[summary] Wrote {summary_path}")


def write_state_json(
    config: dict[str, Any],
    repo_info: dict[str, dict[str, str]],
    verified_outputs: dict[tuple[int, int, str], str],
    error_entries: dict[tuple[int, int, str], str],
) -> None:
    """Write consolidated results/state.json for the GitHub Pages leaderboard."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    versions = get_tool_versions()
    cpu = get_cpu_model()
    kernel = platform.release()
    generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Index puzzle config metadata
    puzzle_meta: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    meta_by_label: dict[tuple[int, int, str], dict[str, Any]] = {}
    for p in config["puzzles"]:
        key = (p["day"], p["part"])
        puzzle_meta[key].append(p)
        meta_by_label[(p["day"], p["part"], p["label"])] = p

    # Load all existing hyperfine JSON exports keyed by (day, part)
    hf_by_puzzle: dict[tuple[int, int], dict[str, dict[str, Any]]] = {}
    for jf in RESULTS_DIR.glob("day*_part*.json"):
        m = re.match(r"day(\d+)_part(\d+)", jf.stem)
        if not m:
            continue
        day, part = int(m.group(1)), int(m.group(2))
        data = json.loads(jf.read_text(encoding="utf-8"))
        by_cmd: dict[str, dict[str, Any]] = {}
        for r in data.get("results", []):
            by_cmd[r["command"]] = r
        hf_by_puzzle[(day, part)] = by_cmd

    all_keys = sorted(set(puzzle_meta.keys()) | set(hf_by_puzzle.keys()))
    puzzles_out: list[dict[str, Any]] = []

    for day, part in all_keys:
        cfgs = puzzle_meta.get((day, part), [])
        hf_results = hf_by_puzzle.get((day, part), {})

        ranked_items: list[dict[str, Any]] = []
        disqualified_items: list[dict[str, Any]] = []
        errored_items: list[dict[str, Any]] = []

        seen_labels: set[str] = set()
        for p in cfgs:
            label = p["label"]
            seen_labels.add(label)
            if p.get("disqualified"):
                disqualified_items.append(
                    {
                        "contestant": p["contestant"],
                        "label": label,
                        "language": p["language"],
                        "status": "disqualified",
                        "reason": p.get("disqualified_reason", "Disqualified"),
                    }
                )
            elif (day, part, label) in error_entries:
                errored_items.append(
                    {
                        "contestant": p["contestant"],
                        "label": label,
                        "language": p["language"],
                        "status": "error",
                        "reason": error_entries[(day, part, label)],
                    }
                )
            elif label in hf_results:
                r = hf_results[label]
                out_raw = verified_outputs.get((day, part, label), "")
                out_last = strip_ansi(out_raw.splitlines()[-1]).strip() if out_raw else ""
                item_dict: dict[str, Any] = {
                    "contestant": p["contestant"],
                    "label": label,
                    "language": p["language"],
                    "status": "ranked",
                    "mean": r["mean"],
                    "stddev": r.get("stddev") or 0.0,
                    "min": r["min"],
                    "max": r["max"],
                    "runs": len(r.get("times", [])),
                    "output": out_last,
                }
                if p.get("notice"):
                    item_dict["notice"] = p["notice"]
                ranked_items.append(item_dict)

        # Include any unexpected commands present in JSON exports
        for label, r in hf_results.items():
            if label in seen_labels:
                continue
            out_raw = verified_outputs.get((day, part, label), "")
            out_last = strip_ansi(out_raw.splitlines()[-1]).strip() if out_raw else ""
            ranked_items.append(
                {
                    "contestant": label.split()[0].lower(),
                    "label": label,
                    "language": "",
                    "status": "ranked",
                    "mean": r["mean"],
                    "stddev": r.get("stddev") or 0.0,
                    "min": r["min"],
                    "max": r["max"],
                    "runs": len(r.get("times", [])),
                    "output": out_last,
                }
            )

        ranked_items.sort(key=lambda x: x["mean"])
        if ranked_items:
            fastest_mean = ranked_items[0]["mean"]
            for idx, item in enumerate(ranked_items, start=1):
                item["rank"] = idx
                item["relative"] = (
                    item["mean"] / fastest_mean if fastest_mean > 0 else 1.0
                )

        combined = ranked_items + disqualified_items + errored_items
        if combined:
            puzzles_out.append({"day": day, "part": part, "entries": combined})

    repos_out = {
        k: {
            "name": v["name"],
            "url": v["url"],
            "sha": v["sha"],
            "full_sha": v["full_sha"],
            "commit_date": v["commit_date"],
            "commit_message": v["commit_message"],
        }
        for k, v in repo_info.items()
    }

    state = {
        "generated_at": generated_at,
        "environment": {
            "runner": get_runner_name(),
            "os": get_os_pretty_name(),
            "kernel": kernel,
            "cpu": cpu,
            "cores": os.cpu_count() or 0,
            "memory": get_memory_gib(),
            "toolchains": versions,
        },
        "repos": repos_out,
        "puzzles": puzzles_out,
    }

    state_path = RESULTS_DIR / "state.json"
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"[state] Wrote {state_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="AoC 2026 Hyperfine Benchmarking")
    parser.add_argument("--day", type=int, help="Filter to a specific day")
    parser.add_argument("--part", type=int, help="Filter to a specific part (1 or 2)")
    parser.add_argument("--update", action="store_true", help="Pull latest commits from all repos")
    parser.add_argument("--rebuild", action="store_true", help="Force recompile all binaries")
    parser.add_argument("--build-only", action="store_true", help="Sync and build without verifying/benchmarking")
    parser.add_argument("--skip-build", action="store_true", help="Skip compilation steps")
    parser.add_argument("--check-only", action="store_true", help="Build and verify outputs without running hyperfine")
    parser.add_argument("--warmup", type=int, default=5, help="Hyperfine warmup runs (default: 5)")
    parser.add_argument("--runs", type=int, default=20, help="Hyperfine min runs (default: 20)")
    parser.add_argument(
        "--allow-entry-errors",
        action="store_true",
        help="Record build/verify errors in state.json without exiting non-zero",
    )
    args = parser.parse_args()

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    repo_info = sync_repos(config["repos"], update=args.update)

    grouped: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for item in config["puzzles"]:
        if args.day is not None and item["day"] != args.day:
            continue
        if args.part is not None and item["part"] != args.part:
            continue
        grouped[(item["day"], item["part"])].append(item)

    if not grouped:
        print("No matching puzzle entries found for the requested filter.", file=sys.stderr)
        return 1

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    verified_outputs = load_verified_outputs()
    error_entries: dict[tuple[int, int, str], str] = {}
    any_failure = False

    for (day, part) in sorted(grouped.keys()):
        entries = grouped[(day, part)]
        print(f"\n=== Day {day} Part {part} ===")

        active_entries: list[dict[str, Any]] = []
        for entry in entries:
            if entry.get("disqualified"):
                reason = entry.get("disqualified_reason", "disqualified")
                print(f"[skip] {entry['label']}: DISQUALIFIED ({reason})")
                verified_outputs.pop((day, part, entry["label"]), None)
            else:
                active_entries.append(entry)

        if not active_entries:
            continue

        puzzle_run_dir = CACHE_ROOT / "run" / f"d{day}_p{part}"
        has_collision = detect_cwd_collisions(active_entries, repo_info)

        staged_cmds: list[tuple[dict[str, Any], list[str], Path]] = []
        for idx, entry in enumerate(active_entries):
            entry_dir = (
                puzzle_run_dir / f"entry_{idx}_{entry['contestant']}"
                if has_collision
                else puzzle_run_dir
            )
            try:
                argv = build_and_stage_entry(
                    entry,
                    repo_info,
                    entry_dir,
                    rebuild=args.rebuild,
                    skip_build=args.skip_build,
                )
                staged_cmds.append((entry, argv, entry_dir))
            except Exception as exc:
                msg = str(exc).splitlines()[0][:120]
                print(f"[error] Build/stage failed for {entry['label']}: {exc}", file=sys.stderr)
                error_entries[(day, part, entry["label"])] = f"Build failed: {msg}"
                any_failure = True

        if args.build_only:
            continue

        verified_for_puzzle: list[tuple[dict[str, Any], list[str], Path]] = []
        for entry, argv, entry_dir in staged_cmds:
            try:
                ok, stdout, stderr = verify_entry(entry["label"], argv, entry_dir)
                if ok:
                    last_line = strip_ansi(stdout.splitlines()[-1]).strip()
                    print(f"[verify] {entry['label']}: OK -> {last_line}")
                    verified_outputs[(day, part, entry["label"])] = stdout
                    verified_for_puzzle.append((entry, argv, entry_dir))
                else:
                    msg = (stderr or "empty stdout").splitlines()[0][:120]
                    print(
                        f"[verify] {entry['label']}: FAILED (stdout={stdout!r}, stderr={stderr!r})",
                        file=sys.stderr,
                    )
                    verified_outputs.pop((day, part, entry["label"]), None)
                    error_entries[(day, part, entry["label"])] = f"Verify failed: {msg}"
                    any_failure = True
            except Exception as exc:
                msg = str(exc).splitlines()[0][:120]
                print(f"[verify] {entry['label']}: ERROR ({exc})", file=sys.stderr)
                error_entries[(day, part, entry["label"])] = f"Runtime error: {msg}"
                any_failure = True

        if args.check_only or not verified_for_puzzle:
            continue

        md_out = RESULTS_DIR / f"day{day}_part{part}.md"
        json_out = RESULTS_DIR / f"day{day}_part{part}.json"

        hf_cmd = [
            "hyperfine",
            "--warmup",
            str(args.warmup),
            "--min-runs",
            str(args.runs),
            "--export-markdown",
            str(md_out),
            "--export-json",
            str(json_out),
        ]

        if not has_collision:
            hf_cmd.append("--shell=none")
            for entry, argv, _ in verified_for_puzzle:
                hf_cmd.extend(["-n", entry["label"], shlex.join(argv)])
            hf_cwd = puzzle_run_dir
        else:
            for entry, argv, entry_dir in verified_for_puzzle:
                cmd_str = f"cd {shlex.quote(str(entry_dir))} && {shlex.join(argv)}"
                hf_cmd.extend(["-n", entry["label"], cmd_str])
            hf_cwd = CACHE_ROOT

        print(f"[bench] Running Hyperfine for Day {day} Part {part}...")
        run_cmd(hf_cmd, cwd=hf_cwd)

    if not args.build_only:
        save_verified_outputs(verified_outputs)
    if not args.build_only and not args.check_only:
        generate_summary(config, repo_info, verified_outputs)
        write_state_json(config, repo_info, verified_outputs, error_entries)

    if any_failure and not args.allow_entry_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
