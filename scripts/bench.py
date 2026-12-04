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
HISTORY_PATH = RESULTS_DIR / "history.json"
HALL_OF_SHAME_PATH = RESULTS_DIR / "hall_of_shame.json"
HALL_OF_SHAME_THRESHOLD = 25.0
MAX_HISTORY_PER_ENTRY = 50
CACHE_ROOT = Path.home() / ".cache" / "aoc2026-bench"


def _entry_key(entry: dict[str, Any]) -> str:
    return str(entry.get("id") or entry["contestant"])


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
    "ruby_copy": (["ruby-yjit", "--disable-gems", "--yjit"], ".rb"),
    "lolcode_copy": (["lci"], ".lol"),
    "php_copy": (["php"], ".php"),
    "lisp_copy": (["sbcl", "--script"], ".lisp"),
    "elixir_copy": (["elixir"], ".exs"),
}


def _stage_script_with_inputs(
    src: Path,
    dst: Path,
    build: dict[str, Any],
    repo_path: Path,
    contestant: str,
    entry_run_dir: Path,
) -> None:
    """Stage a script, copying inputs and rewriting Windows path prefixes when configured."""
    if "inputs" in build or "rewrite_win_prefix" in build:
        data_dir = entry_run_dir / f"{contestant}_data"
        for inp in build.get("inputs", []):
            inp_src = repo_path / inp
            if not inp_src.exists():
                raise FileNotFoundError(f"Missing script input: {inp_src}")
            copy_file(inp_src, data_dir / inp)
        text = src.read_text(encoding="utf-8")
        if "rewrite_win_prefix" in build:
            text = rewrite_windows_paths(text, build["rewrite_win_prefix"], data_dir)
        dst.write_text(text, encoding="utf-8")
    else:
        copy_file(src, dst)


def _stage_hphp_project(proj_src: Path, proj_stage: Path) -> None:
    if proj_stage.exists():
        shutil.rmtree(proj_stage)
    proj_stage.mkdir(parents=True, exist_ok=True)
    for item in ("hphp.yaml", "hphp.lock"):
        if (proj_src / item).exists():
            copy_file(proj_src / item, proj_stage / item)
    if (proj_src / "src").exists():
        shutil.copytree(proj_src / "src", proj_stage / "src", dirs_exist_ok=True)


def _java_major_version() -> int:
    """Return the installed javac major version (cached)."""
    cached = getattr(_java_major_version, "_cached", None)
    if cached is not None:
        return cached
    major = 0
    try:
        res = run_cmd(["javac", "-version"], capture=True, check=False)
        raw = (res.stdout or res.stderr or "").strip()
        m = re.search(r"(\d+)", raw)
        if m:
            major = int(m.group(1))
    except FileNotFoundError:
        major = 0
    setattr(_java_major_version, "_cached", major)
    return major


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
    ekey = _entry_key(entry)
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
        py_dst = entry_run_dir / f"{ekey}_d{day}_p{part}.py"
        _stage_script_with_inputs(src, py_dst, build, repo_path, ekey, entry_run_dir)
        return ["python3", str(py_dst), *extra_args]

    if btype in _INTERPRETED_SPECS:
        runner_cmd, default_ext = _INTERPRETED_SPECS[btype]
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source for {btype}: {src}")
        ext = src.suffix or default_ext
        dst = entry_run_dir / f"{ekey}_d{day}_p{part}{ext}"
        _stage_script_with_inputs(src, dst, build, repo_path, ekey, entry_run_dir)
        runtime_cmd = [build["runtime"]] if "runtime" in build else runner_cmd
        runtime_args = [str(a) for a in build.get("runtime_args", [])]
        return [*runtime_cmd, *runtime_args, str(dst), *extra_args]

    if btype in ("js_copy", "ts_copy"):
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source for {btype}: {src}")
        default_runtime = "node" if btype == "js_copy" else "bun"
        runtime = build.get("runtime", default_runtime)
        runtime_args = [str(a) for a in build.get("runtime_args", [])]
        dst = entry_run_dir / f"{ekey}_d{day}_p{part}{src.suffix}"
        _stage_script_with_inputs(src, dst, build, repo_path, ekey, entry_run_dir)
        return [runtime, *runtime_args, str(dst), *extra_args]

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

    if btype == "lolcode_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing LOLCODE source: {src}")
        staged_lol = entry_run_dir / f"{ekey}_d{day}_p{part}.lol"
        _stage_script_with_inputs(src, staged_lol, build, repo_path, ekey, entry_run_dir)
        bin_path = bin_dir / f"{ekey}_lolcode"
        needs_compile = (
            rebuild
            or not bin_path.exists()
            or src.stat().st_mtime > bin_path.stat().st_mtime
        )
        if not skip_build and needs_compile:
            print(f"[build] LOLCODE->C: {entry['label']} (Day {day} Part {part})")
            compiler = WORKSPACE / "scripts" / "lolc.py"
            run_cmd(["python3", str(compiler), str(staged_lol), "-o", str(bin_path)])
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
        classes_dir = bin_dir / f"{ekey}_java"
        if "source_dir" in build:
            src_dir = repo_path / build["source_dir"]
            if not src_dir.exists():
                raise FileNotFoundError(f"Missing Java source_dir: {src_dir}")
            sources = sorted(src_dir.rglob("*.java"))
            if not sources:
                raise FileNotFoundError(f"No .java files found in {src_dir}")
            default_main = "Main"
            compile_cwd = src_dir
            max_mtime = max(s.stat().st_mtime for s in sources)
        else:
            src = repo_path / build["source"]
            if not src.exists():
                raise FileNotFoundError(f"Missing Java source: {src}")
            if "rewrite_prefix" in build or "inputs" in build:
                data_dir = entry_run_dir / f"{ekey}_data"
                for inp in build.get("inputs", []):
                    inp_src = repo_path / inp
                    if not inp_src.exists():
                        raise FileNotFoundError(f"Missing Java input: {inp_src}")
                    copy_file(inp_src, data_dir / inp)
                text = src.read_text(encoding="utf-8")
                prefix = build.get("rewrite_prefix")
                if prefix:
                    text = text.replace(prefix, f"{data_dir.as_posix().rstrip('/')}/")
                src_stage = entry_run_dir / f"{ekey}_java_src" / src.name
                src_stage.parent.mkdir(parents=True, exist_ok=True)
                src_stage.write_text(text, encoding="utf-8")
                sources = [src_stage]
                compile_cwd = src_stage.parent
            else:
                sources = [src]
                compile_cwd = src.parent
            default_main = src.stem
            max_mtime = src.stat().st_mtime

        main_class = build.get("main_class", default_main)
        preview_flags: list[str] = []
        compile_preview_flags: list[str] = []
        if build.get("instance_main"):
            jver = _java_major_version()
            if 0 < jver < 25:
                compile_preview_flags = ["--release", str(jver), "--enable-preview"]
                preview_flags = ["--enable-preview"]

        marker = classes_dir / ".built"
        needs_compile = (
            rebuild
            or not marker.exists()
            or max_mtime > marker.stat().st_mtime
        )
        if not skip_build and needs_compile:
            print(f"[build] Java: {entry['label']} (Day {day} Part {part})")
            if classes_dir.exists():
                shutil.rmtree(classes_dir)
            classes_dir.mkdir(parents=True, exist_ok=True)
            flags = build.get("flags", [])
            run_cmd(
                [
                    "javac",
                    *compile_preview_flags,
                    *flags,
                    "-d",
                    str(classes_dir),
                    *(str(s) for s in sources),
                ],
                cwd=compile_cwd,
            )
            marker.write_text("ok\n", encoding="utf-8")
        return ["java", *preview_flags, "-cp", str(classes_dir), main_class, *extra_args]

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

    if btype == "hphp_build":
        src = repo_path / build["source"]
        if not src.exists():
            raise FileNotFoundError(f"Missing HolyPHP source: {src}")
        proj_src = (
            repo_path / build["project_dir"]
            if "project_dir" in build
            else src.parent
        )
        proj_stage = CACHE_ROOT / "hphp-build" / f"{contestant}_d{day}_p{part}"
        bin_path = bin_dir / f"{contestant}_hphp"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] HolyPHP: {entry['label']} (Day {day} Part {part})")
            _stage_hphp_project(proj_src, proj_stage)
            try:
                rel_src = src.relative_to(proj_src)
                staged_src = proj_stage / rel_src
            except ValueError:
                staged_src = proj_stage / src.name
            if not staged_src.exists():
                copy_file(src, staged_src)
            run_cmd(
                ["hphp", "build", str(staged_src), "-o", str(bin_path)],
                cwd=proj_stage,
            )
            bin_path.chmod(0o755)
        return [str(bin_path), *extra_args]

    if btype == "hphp_wrapper":
        proj_src = repo_path / build.get("project_dir", ".")
        proj_stage = CACHE_ROOT / "hphp-build" / f"{contestant}_d{day}_p{part}"
        bin_path = bin_dir / f"{contestant}_hphp"
        if not skip_build and (rebuild or not bin_path.exists()):
            print(f"[build] HolyPHP: {entry['label']} (Day {day} Part {part})")
            _stage_hphp_project(proj_src, proj_stage)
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
        "ruby-yjit": ["ruby-yjit", "--yjit", "-v"],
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


def load_hall_of_shame() -> dict[str, dict[str, Any]]:
    """Load permanent Hall of Shame records (entries remain forever)."""
    if HALL_OF_SHAME_PATH.exists():
        return json.loads(HALL_OF_SHAME_PATH.read_text(encoding="utf-8"))
    return {}


def save_hall_of_shame(shame: dict[str, dict[str, Any]]) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    HALL_OF_SHAME_PATH.write_text(json.dumps(shame, indent=2) + "\n", encoding="utf-8")


def update_hall_of_shame(
    puzzles_out: list[dict[str, Any]],
    repos_out: dict[str, dict[str, Any]],
    generated_at: str,
) -> list[dict[str, Any]]:
    """Preserve all prior Hall of Shame entries forever and induct new qualifying entries."""
    shame = load_hall_of_shame()
    for rec in shame.values():
        rec["retired"] = True

    for puzzle in puzzles_out:
        day = puzzle["day"]
        part = puzzle["part"]
        ranked = [e for e in puzzle.get("entries", []) if e.get("status") == "ranked"]
        if not ranked:
            continue
        fastest = ranked[0]

        for entry in ranked:
            rel = entry.get("relative", 1.0)
            explicit = entry.get("hall_of_shame")
            if rel < HALL_OF_SHAME_THRESHOLD and not explicit:
                continue

            ekey = _entry_key(entry)
            skey = f"{day}:{part}:{ekey}:{entry.get('language', '')}"
            is_honorary = bool(explicit) and rel < HALL_OF_SHAME_THRESHOLD
            reason = (
                str(explicit)
                if explicit
                else f">= {int(HALL_OF_SHAME_THRESHOLD)}x slower than fastest"
            )
            rinfo = repos_out.get(entry["contestant"], {})
            commit = entry.get("best_commit") or rinfo.get("sha", "")
            full_sha = entry.get("best_full_sha") or rinfo.get("full_sha", "")
            existing = shame.get(skey)

            if existing is None:
                shame[skey] = {
                    "key": skey,
                    "day": day,
                    "part": part,
                    "contestant": entry["contestant"],
                    "label": entry["label"],
                    "language": entry.get("language", ""),
                    "complexity": entry.get("complexity", ""),
                    "complexity_note": entry.get("complexity_note", ""),
                    "notice": entry.get("notice", ""),
                    "mean": entry["mean"],
                    "stddev": entry.get("stddev", 0.0),
                    "relative": rel,
                    "commit": commit,
                    "full_sha": full_sha,
                    "inducted_at": entry.get("best_timestamp") or generated_at,
                    "fastest_contestant": fastest["contestant"],
                    "fastest_label": fastest["label"],
                    "fastest_language": fastest.get("language", ""),
                    "fastest_mean": fastest["mean"],
                    "is_honorary": is_honorary,
                    "reason": reason,
                    "retired": False,
                }
            else:
                existing["retired"] = False
                if explicit:
                    existing["reason"] = str(explicit)
                if is_honorary or rel > existing.get("relative", 0.0):
                    existing.update(
                        {
                            "label": entry["label"],
                            "complexity": entry.get("complexity", ""),
                            "complexity_note": entry.get("complexity_note", ""),
                            "notice": entry.get("notice", ""),
                            "mean": entry["mean"],
                            "stddev": entry.get("stddev", 0.0),
                            "relative": rel,
                            "commit": commit,
                            "full_sha": full_sha,
                            "fastest_contestant": fastest["contestant"],
                            "fastest_label": fastest["label"],
                            "fastest_language": fastest.get("language", ""),
                            "fastest_mean": fastest["mean"],
                            "is_honorary": is_honorary,
                        }
                    )

    save_hall_of_shame(shame)
    return sorted(shame.values(), key=lambda x: -x.get("relative", 0.0))


def load_history() -> dict[str, list[dict[str, Any]]]:
    """Load per-entry run history, bootstrapping from results/state.json if needed."""
    if HISTORY_PATH.exists():
        return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))

    state_file = RESULTS_DIR / "state.json"
    if not state_file.exists():
        return {}

    old_state = json.loads(state_file.read_text(encoding="utf-8"))
    env = old_state.get("environment", {})
    repos = old_state.get("repos", {})
    default_ts = old_state.get("generated_at", "")
    default_cpu = env.get("cpu", "")
    default_runner = env.get("runner", "")

    bootstrapped: dict[str, list[dict[str, Any]]] = {}
    for p in old_state.get("puzzles", []):
        day = p["day"]
        part = p["part"]
        for entry in p.get("entries", []):
            if entry.get("status") != "ranked":
                continue
            contestant = entry["contestant"]
            hkey = f"{day}:{part}:{contestant}"
            if entry.get("history"):
                bootstrapped[hkey] = [
                    {k: v for k, v in run.items() if k != "is_best"}
                    for run in reversed(entry["history"])
                ]
            else:
                rinfo = repos.get(contestant, {})
                bootstrapped[hkey] = [
                    {
                        "timestamp": default_ts,
                        "mean": entry["mean"],
                        "stddev": entry.get("stddev", 0.0),
                        "min": entry["min"],
                        "max": entry["max"],
                        "runs": entry.get("runs", 0),
                        "output": entry.get("output", ""),
                        "language": entry.get("language", ""),
                        "label": entry.get("label", ""),
                        "commit": rinfo.get("sha", ""),
                        "full_sha": rinfo.get("full_sha", ""),
                        "cpu": default_cpu,
                        "runner": default_runner,
                    }
                ]
    return bootstrapped


def save_history(history: dict[str, list[dict[str, Any]]]) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")


def append_history_run(
    runs: list[dict[str, Any]], new_rec: dict[str, Any]
) -> list[dict[str, Any]]:
    """Append a run record, deduping by (timestamp, commit) and always retaining the fastest run."""
    ts = new_rec.get("timestamp", "")
    commit = new_rec.get("full_sha") or new_rec.get("commit", "")
    for existing in runs:
        ex_commit = existing.get("full_sha") or existing.get("commit", "")
        if existing.get("timestamp", "") == ts and ex_commit == commit:
            return list(runs)

    updated = [*runs, new_rec]
    if len(updated) <= MAX_HISTORY_PER_ENTRY:
        return updated

    best_idx = min(range(len(updated)), key=lambda i: updated[i]["mean"])
    cutoff = len(updated) - MAX_HISTORY_PER_ENTRY
    if best_idx >= cutoff:
        return updated[cutoff:]

    best_rec = updated[best_idx]
    tail = updated[cutoff + 1 :]
    return [best_rec, *tail]


def _make_history_record(
    hf_res: dict[str, Any],
    verified_outputs: dict[tuple[int, int, str], str],
    day: int,
    part: int,
    label: str,
    language: str,
    repo_entry: dict[str, str],
    timestamp: str,
    cpu: str,
    runner: str,
    source_state: dict[str, str] | None = None,
) -> dict[str, Any]:
    out_raw = verified_outputs.get((day, part, label), "")
    out_last = strip_ansi(out_raw.splitlines()[-1]).strip() if out_raw else ""
    src_state = source_state or {}
    full_sha = src_state.get("own_source_sha") or repo_entry.get("full_sha", "")
    short_sha = full_sha[:7] if full_sha else repo_entry.get("sha", "")
    rec: dict[str, Any] = {
        "timestamp": timestamp,
        "mean": hf_res["mean"],
        "stddev": hf_res.get("stddev") or 0.0,
        "min": hf_res["min"],
        "max": hf_res["max"],
        "runs": len(hf_res.get("times", [])),
        "output": out_last,
        "language": language,
        "label": label,
        "commit": short_sha,
        "full_sha": full_sha,
        "cpu": cpu,
        "runner": runner,
    }
    if src_state.get("source_sig"):
        rec["source_sig"] = src_state["source_sig"]
    if src_state.get("build_hash"):
        rec["build_hash"] = src_state["build_hash"]
    return rec


_BUILD_TOOL_MAP: dict[str, list[str]] = {
    "python_copy": ["python3"],
    "ruby_copy": ["ruby-yjit"],
    "lolcode_copy": ["lci"],
    "lolcode_build": ["gcc", "python3"],
    "php_copy": ["php"],
    "lua_copy": ["lua5.4"],
    "js_copy": ["node"],
    "ts_copy": ["bun"],
    "lisp_copy": ["sbcl"],
    "elixir_copy": ["elixir"],
    "c_build": ["gcc"],
    "cpp_build": ["g++"],
    "holyc_build": ["hcc"],
    "go_build": ["go"],
    "crystal_build": ["crystal"],
    "cargo_release": ["rustc"],
    "zig_build": ["zig"],
    "java_build": ["javac", "java"],
    "kotlin_build": ["kotlinc", "java"],
    "dotnet_release": ["dotnet"],
    "nasm_elf64": ["nasm"],
    "hphp_build": ["hphp"],
    "hphp_wrapper": ["hphp"],
}


def _submission_tracked_paths(
    entry: dict[str, Any], repo_info: dict[str, Any]
) -> list[tuple[str, str]]:
    """Collect (repo_key, rel_path) pairs whose commits affect this submission."""
    contestant = entry["contestant"]
    build = entry.get("build", {})
    btype = build.get("type", "")
    tracked: list[tuple[str, str]] = []

    if "source" in build:
        tracked.append((contestant, str(build["source"])))
    if "source_dir" in build:
        tracked.append((contestant, str(build["source_dir"])))
    if btype == "cargo_release" and "manifest_dir" in build:
        tracked.append((contestant, str(build["manifest_dir"])))
    if btype == "dotnet_release" and "project" in build:
        tracked.append((contestant, str(build["project"])))
    if btype in ("hphp_build", "hphp_wrapper"):
        proj_prefix = str(build.get("project_dir", ".")).strip("./")
        prefix = f"{proj_prefix}/" if proj_prefix else ""
        if btype == "hphp_wrapper" and "import_name" in build:
            tracked.append((contestant, f"{prefix}src/{build['import_name']}.hphp"))
        if btype == "hphp_wrapper" or "project_dir" in build:
            repo_path = Path(repo_info[contestant]["path"])
            for extra_file in ("hphp.yaml", "hphp.lock"):
                rel = f"{prefix}{extra_file}"
                if (repo_path / rel).exists():
                    tracked.append((contestant, rel))
    if "arg_file" in build:
        tracked.append((contestant, str(build["arg_file"])))
    for inp in build.get("inputs", []):
        tracked.append((contestant, str(inp)))
    for cf in build.get("cwd_files", []):
        tracked.append((str(cf.get("repo", contestant)), str(cf["src"])))

    return sorted(set((r, Path(p).as_posix()) for r, p in tracked))


def _git_last_commit_for_paths(repo_path: Path, rel_paths: list[str]) -> str:
    if not rel_paths or not (repo_path / ".git").exists():
        return ""
    res = run_cmd(
        ["git", "-C", str(repo_path), "log", "-1", "--format=%H", "--", *rel_paths],
        capture=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else ""


def _git_is_ancestor(repo_path: Path, ancestor_sha: str, descendant_sha: str) -> bool:
    if not ancestor_sha or not descendant_sha or not (repo_path / ".git").exists():
        return False
    if ancestor_sha == descendant_sha:
        return True
    res = run_cmd(
        [
            "git",
            "-C",
            str(repo_path),
            "merge-base",
            "--is-ancestor",
            ancestor_sha,
            descendant_sha,
        ],
        capture=True,
        check=False,
    )
    return res.returncode == 0


def get_entry_source_state(
    entry: dict[str, Any], repo_info: dict[str, Any]
) -> dict[str, str]:
    contestant = entry["contestant"]
    contestant_repo = Path(repo_info[contestant]["path"])
    tracked = _submission_tracked_paths(entry, repo_info)
    own_paths = [p for r, p in tracked if r == contestant]
    own_sha = _git_last_commit_for_paths(contestant_repo, own_paths)
    if not own_sha:
        own_sha = repo_info[contestant].get("full_sha", "")

    sig_parts: list[str] = []
    for rkey, rel_p in tracked:
        rpath = Path(repo_info[rkey]["path"]) if rkey in repo_info else contestant_repo
        csha = _git_last_commit_for_paths(rpath, [rel_p]) or repo_info.get(
            rkey, {}
        ).get("full_sha", "")
        sig_parts.append(f"{rkey}:{rel_p}:{csha}")

    source_sig = hashlib.sha256("\n".join(sig_parts).encode("utf-8")).hexdigest()[:16]
    build = entry.get("build", {})
    build_obj: dict[str, Any] = {"language": entry.get("language", ""), "build": build}
    btype = build.get("type", "")
    if btype == "ruby_copy" and "runtime" not in build:
        build_obj["runner"] = _INTERPRETED_SPECS[btype][0]
    build_payload = json.dumps(build_obj, sort_keys=True)
    build_hash = hashlib.sha256(build_payload.encode("utf-8")).hexdigest()[:16]
    return {
        "own_source_sha": own_sha,
        "source_sig": source_sig,
        "build_hash": build_hash,
    }


def _relevant_tools_for_entry(
    entry: dict[str, Any], cur_versions: dict[str, str]
) -> list[str]:
    build = entry.get("build", {})
    runtime = build.get("runtime")
    if runtime and runtime in cur_versions:
        return [str(runtime)]
    return _BUILD_TOOL_MAP.get(build.get("type", ""), list(cur_versions.keys()))


def _find_prev_error(
    prev_state: dict[str, Any] | None,
    day: int,
    part: int,
    contestant: str,
    active_lang: str,
) -> dict[str, Any] | None:
    """Find a previous error record for (day, part, contestant, language) in state.json."""
    if not prev_state:
        return None
    for pz in prev_state.get("puzzles", []):
        if pz.get("day") == day and pz.get("part") == part:
            for pe in pz.get("entries", []):
                if (
                    pe.get("contestant") == contestant
                    and pe.get("status") == "error"
                    and (pe.get("language") or active_lang) == active_lang
                ):
                    return pe
    return None


def entry_needs_benchmark(
    entry: dict[str, Any],
    repo_info: dict[str, Any],
    history: dict[str, list[dict[str, Any]]],
    prev_state: dict[str, Any] | None,
    cur_versions: dict[str, str],
    src_state: dict[str, str],
) -> tuple[bool, str, str | None]:
    """Decide whether a submission needs benchmarking; returns (needed, reason, preserved_error)."""
    day = entry["day"]
    part = entry["part"]
    contestant = entry["contestant"]
    active_lang = entry["language"]
    hkey = f"{day}:{part}:{_entry_key(entry)}"

    lang_runs = [
        r
        for r in history.get(hkey, [])
        if (r.get("language") or active_lang) == active_lang
    ]
    if lang_runs:
        last_run = lang_runs[-1]
        if last_run.get("build_hash") and last_run["build_hash"] != src_state["build_hash"]:
            return (True, "build config changed", None)
        if last_run.get("source_sig"):
            if last_run["source_sig"] == src_state["source_sig"]:
                return (False, "unchanged source", None)
            return (True, f"source updated ({src_state['own_source_sha'][:7]})", None)

        last_sha = last_run.get("full_sha", "")
        own_sha = src_state["own_source_sha"]
        repo_path = Path(repo_info[contestant]["path"])
        if own_sha and last_sha and (
            own_sha == last_sha or _git_is_ancestor(repo_path, own_sha, last_sha)
        ):
            return (False, "no commits to submission files", None)
        return (True, f"new commit ({own_sha[:7]})", None)

    if prev_state:
        prev_err = _find_prev_error(prev_state, day, part, contestant, active_lang)
        if prev_err:
            prev_tools = prev_state.get("environment", {}).get("toolchains", {})
            rel_tools = _relevant_tools_for_entry(entry, cur_versions)
            tools_unchanged = all(
                prev_tools.get(t) == cur_versions.get(t) for t in rel_tools
            )
            prev_repo_sha = (
                prev_state.get("repos", {}).get(contestant, {}).get("full_sha", "")
            )
            own_sha = src_state["own_source_sha"]
            repo_path = Path(repo_info[contestant]["path"])
            source_unchanged = (
                prev_err.get("source_sig") == src_state["source_sig"]
                if prev_err.get("source_sig")
                else bool(
                    own_sha
                    and prev_repo_sha
                    and _git_is_ancestor(repo_path, own_sha, prev_repo_sha)
                )
            )
            build_unchanged = (
                not prev_err.get("build_hash")
                or prev_err.get("build_hash") == src_state["build_hash"]
            )
            if tools_unchanged and source_unchanged and build_unchanged:
                return (
                    False,
                    "unchanged failing submission",
                    prev_err.get("reason", "Verify failed"),
                )
            return (True, "retrying previously failing submission", None)

    return (True, "no prior benchmark", None)


def merge_hyperfine_json(
    json_out: Path, tmp_json: Path, active_labels: set[str]
) -> None:
    """Merge partial Hyperfine JSON results into existing json_out without losing untouched entries."""
    new_data = json.loads(tmp_json.read_text(encoding="utf-8"))
    if not json_out.exists():
        json_out.write_text(json.dumps(new_data, indent=2) + "\n", encoding="utf-8")
        return

    old_data = json.loads(json_out.read_text(encoding="utf-8"))
    by_cmd: dict[str, dict[str, Any]] = {}
    for res in old_data.get("results", []):
        cmd = res.get("command", "")
        if cmd in active_labels:
            by_cmd[cmd] = res
    for res in new_data.get("results", []):
        by_cmd[res["command"]] = res

    merged = {"results": list(by_cmd.values())}
    json_out.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")


_SORT_CALL_RE = re.compile(
    r"(?:\b(?:rsort|sort|sorted)\s*\(|\.(?:sort_by|sort_unstable|sort)\s*\("
    r"|\.most_common\s*\(\s*\)|slices\.Sort|sort\.Slice|Arrays\.sort|std::sort|table\.sort)"
)
_LOOP_RE = re.compile(r"^\s*(?:for|while|loop)\b")


def _resolve_entry_source(entry: dict[str, Any], repo_path: Path) -> Path | None:
    build = entry.get("build", {})
    if "source" in build:
        return repo_path / build["source"]
    btype = build.get("type")
    if btype == "cargo_release" and "manifest_dir" in build:
        return repo_path / build["manifest_dir"] / "src" / "main.rs"
    if btype == "hphp_wrapper" and "import_name" in build:
        return repo_path / "src" / f"{build['import_name']}.hphp"
    return None


def _strip_comments_and_strings(text: str, ext: str) -> str:
    if ext == ".py":
        text = re.sub(r"#.*", "", text)
    elif ext == ".lua":
        text = re.sub(r"--\[\[.*?\]\]", "", text, flags=re.S)
        text = re.sub(r"--.*", "", text)
    elif ext in (".rb", ".cr", ".exs"):
        text = re.sub(r"#.*", "", text)
    elif ext in (".asm", ".s"):
        text = re.sub(r";.*", "", text)
    else:
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"//.*", "", text)
        if ext in (".php", ".hphp"):
            text = re.sub(r"#.*", "", text)
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', text)


def _max_loop_depth(cleaned: str, ext: str) -> int:
    if ext == ".py":
        max_depth = 0
        loop_indents: list[int] = []
        for raw_line in cleaned.splitlines():
            if not raw_line.strip():
                continue
            indent = len(raw_line) - len(raw_line.lstrip(" \t"))
            while loop_indents and indent <= loop_indents[-1]:
                loop_indents.pop()
            if _LOOP_RE.match(raw_line) or re.search(
                r"\bfor\s+\S+\s+in\s+", raw_line
            ):
                if re.match(r"^\s*(?:for|while)\b", raw_line):
                    loop_indents.append(indent)
                    max_depth = max(max_depth, len(loop_indents))
                else:
                    # Generator comprehension adds one effective pass at current depth
                    max_depth = max(max_depth, len(loop_indents) + 1)
        return max_depth

    if ext in (".asm", ".s"):
        # Approximate loop count from local backward-jump labels
        labels: dict[str, int] = {}
        back_jumps = 0
        for idx, line in enumerate(cleaned.splitlines()):
            m_lbl = re.match(r"^\s*(\.?[A-Za-z_][A-Za-z0-9_]*)\s*:", line)
            if m_lbl:
                labels[m_lbl.group(1)] = idx
            m_jmp = re.search(r"\b(?:j[a-z]+|loop[a-z]*)\s+(\.?[A-Za-z_][A-Za-z0-9_]*)", line)
            if m_jmp and m_jmp.group(1) in labels:
                back_jumps += 1
        return min(back_jumps, 3)

    if ext in (".lua", ".rb", ".cr"):
        max_depth = 0
        stack: list[bool] = []
        for line in cleaned.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            is_loop = bool(re.match(r"^(?:for|while|repeat|until)\b", stripped))
            opens = len(re.findall(r"\b(?:for|while|if|function|def|do|class|module|repeat)\b", stripped))
            closes = len(re.findall(r"\b(?:end|until)\b", stripped))
            if is_loop:
                stack.append(True)
                max_depth = max(max_depth, sum(stack))
                opens = max(0, opens - 1)
            for _ in range(opens):
                stack.append(False)
            for _ in range(closes):
                if stack:
                    stack.pop()
        return max_depth

    # Brace-delimited languages (Go, Rust, C, C++, PHP, HPHP, JS, TS, Java, Kotlin, C#, Zig, HolyC)
    max_depth = 0
    brace_stack: list[bool] = []
    pending_loop = False
    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if _LOOP_RE.match(stripped):
            pending_loop = True
        for ch in line:
            if ch == "{":
                brace_stack.append(pending_loop)
                pending_loop = False
                max_depth = max(max_depth, sum(brace_stack))
            elif ch == "}":
                if brace_stack:
                    brace_stack.pop()
    return max_depth


def estimate_complexity(entry: dict[str, Any], repo_path: Path) -> tuple[str, str]:
    """Return (Big-O string, explanation note) from config override or static source inspection."""
    if entry.get("complexity"):
        return (
            str(entry["complexity"]),
            str(entry.get("complexity_note", "Configured time complexity estimate")),
        )
    src_path = _resolve_entry_source(entry, repo_path)
    if not src_path or not src_path.exists():
        return ("", "")

    try:
        raw = src_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ("", "")

    ext = src_path.suffix.lower()
    cleaned = _strip_comments_and_strings(raw, ext)
    has_sort = bool(_SORT_CALL_RE.search(cleaned))
    depth = _max_loop_depth(cleaned, ext)

    if depth == 0:
        label = "O(N log N)" if has_sort else "O(1)"
    elif depth == 1:
        label = "O(N log N)" if has_sort else "O(N)"
    elif depth == 2:
        label = "O(N²)"
    elif depth == 3:
        label = "O(N³)"
    else:
        label = f"O(N^{depth})"
    return (label, "Static estimate from source loop nesting & sort calls")


def generate_summary(state: dict[str, Any]) -> None:
    """Build results/SUMMARY.md directly from the consolidated state dict."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    env = state.get("environment", {})
    repos = state.get("repos", {})
    versions = env.get("toolchains", {})
    now_str = state.get("generated_at", "")
    runner = env.get("runner", "unknown")
    os_name = env.get("os", "unknown")
    kernel = env.get("kernel", "unknown")
    cpu = env.get("cpu", "unknown")
    cores = env.get("cores", 0)
    memory = env.get("memory", "unknown")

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

    for info in repos.values():
        lines.append(
            f"| {info['name']} | {info['url']} | `{info['sha']}` | {info.get('commit_date', '')} |"
        )

    lines.append("")

    puzzles = state.get("puzzles", [])
    if not puzzles:
        lines.append("_No benchmark results found yet._")
    else:
        for puzzle in puzzles:
            day = puzzle["day"]
            part = puzzle["part"]
            lines.extend(
                [
                    f"## Day {day} — Part {part}",
                    "",
                    "| Contestant | Language | Complexity | Mean ± σ | Min | Max | Relative | Verified Output |",
                    "|---|---|---|---|---|---|---|---|",
                ]
            )

            for entry in puzzle.get("entries", []):
                label = entry["label"]
                lang = entry.get("language", "")
                comp_raw = entry.get("complexity", "")
                comp_cell = f"`~{comp_raw}`" if comp_raw else "—"
                status = entry.get("status")
                if status == "ranked":
                    notice = entry.get("notice")
                    history = entry.get("history", [])
                    suffix = f" *(best of {len(history)})*" if len(history) > 1 else ""
                    notice_str = f" *({notice})*" if notice else ""
                    label_display = f"{label}{notice_str}{suffix}"
                    mean_s = fmt_time(entry["mean"])
                    stddev_s = fmt_time(entry.get("stddev", 0.0))
                    min_s = fmt_time(entry["min"])
                    max_s = fmt_time(entry["max"])
                    ratio = entry.get("relative", 1.0)
                    rel_str = "1.00x (fastest)" if entry.get("rank") == 1 else f"{ratio:.2f}x"
                    out_display = entry.get("output") or "—"
                    if len(out_display) > 40:
                        out_display = out_display[:37] + "..."
                    lines.append(
                        f"| {label_display} | {lang} | {comp_cell} | {mean_s} ± {stddev_s} | {min_s} | {max_s} | {rel_str} | `{out_display}` |"
                    )
                elif status == "disqualified":
                    reason = entry.get("reason", "Disqualified")
                    lines.append(
                        f"| ~~{label}~~ | {lang} | {comp_cell} | — | — | — | **Disqualified** ({reason}) | — |"
                    )
                else:
                    reason = entry.get("reason", "failed")
                    lines.append(
                        f"| {label} | {lang} | {comp_cell} | — | — | — | **Error** ({reason}) | — |"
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
    benchmarked_entries: set[tuple[int, int, str]] | None = None,
    entry_source_states: dict[tuple[int, int, str], dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Write consolidated results/state.json with best-ever retention & run history."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    versions = get_tool_versions()
    runner = get_runner_name()
    cpu = get_cpu_model()
    kernel = platform.release()
    generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    benchmarked = benchmarked_entries or set()
    src_states = entry_source_states or {}
    history = load_history()

    # Index puzzle config metadata
    puzzle_meta: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for p in config["puzzles"]:
        key = (p["day"], p["part"])
        puzzle_meta[key].append(p)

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
            contestant = p["contestant"]
            repo_path = Path(repo_info[contestant]["path"]) if contestant in repo_info else WORKSPACE
            seen_labels.add(label)
            if p.get("disqualified"):
                dq_item: dict[str, Any] = {
                    "contestant": contestant,
                    "label": label,
                    "language": p["language"],
                    "status": "disqualified",
                    "reason": p.get("disqualified_reason", "Disqualified"),
                }
                comp, comp_note = estimate_complexity(p, repo_path)
                if comp:
                    dq_item["complexity"] = comp
                    if comp_note:
                        dq_item["complexity_note"] = comp_note
                disqualified_items.append(dq_item)
            elif (day, part, label) in error_entries:
                err_item: dict[str, Any] = {
                    "contestant": contestant,
                    "label": label,
                    "language": p["language"],
                    "status": "error",
                    "reason": error_entries[(day, part, label)],
                }
                if p.get("complexity"):
                    err_item["complexity"] = str(p["complexity"])
                    if p.get("complexity_note"):
                        err_item["complexity_note"] = str(p["complexity_note"])
                sstate = src_states.get((day, part, label), {})
                if sstate.get("source_sig"):
                    err_item["source_sig"] = sstate["source_sig"]
                if sstate.get("build_hash"):
                    err_item["build_hash"] = sstate["build_hash"]
                errored_items.append(err_item)
            else:
                hkey = f"{day}:{part}:{_entry_key(p)}"
                active_lang = p["language"]
                if hkey in history:
                    history[hkey] = [
                        r
                        for r in history[hkey]
                        if (r.get("language") or active_lang) == active_lang
                    ]
                sstate = src_states.get((day, part, label))
                if (day, part, label) in benchmarked and label in hf_results:
                    new_rec = _make_history_record(
                        hf_results[label],
                        verified_outputs,
                        day,
                        part,
                        label,
                        p["language"],
                        repo_info.get(contestant, {}),
                        generated_at,
                        cpu,
                        runner,
                        source_state=sstate,
                    )
                    history[hkey] = append_history_run(history.get(hkey, []), new_rec)
                elif hkey not in history and label in hf_results:
                    new_rec = _make_history_record(
                        hf_results[label],
                        verified_outputs,
                        day,
                        part,
                        label,
                        p["language"],
                        repo_info.get(contestant, {}),
                        generated_at,
                        cpu,
                        runner,
                        source_state=sstate,
                    )
                    history[hkey] = [new_rec]

                runs = history.get(hkey, [])
                if runs:
                    best_idx = min(range(len(runs)), key=lambda i: runs[i]["mean"])
                    best = runs[best_idx]
                    history_out = [
                        {**runs[orig_idx], "is_best": (orig_idx == best_idx)}
                        for orig_idx in range(len(runs) - 1, -1, -1)
                    ]
                    item_dict: dict[str, Any] = {
                        "contestant": contestant,
                        "label": label,
                        "language": best.get("language") or p["language"],
                        "status": "ranked",
                        "mean": best["mean"],
                        "stddev": best.get("stddev") or 0.0,
                        "min": best["min"],
                        "max": best["max"],
                        "runs": best.get("runs", 0),
                        "output": best.get("output", ""),
                        "best_timestamp": best.get("timestamp", generated_at),
                        "best_commit": best.get("commit", ""),
                        "best_full_sha": best.get("full_sha", ""),
                        "best_cpu": best.get("cpu", ""),
                        "history": history_out,
                    }
                    comp, comp_note = estimate_complexity(p, repo_path)
                    if comp:
                        item_dict["complexity"] = comp
                        if comp_note:
                            item_dict["complexity_note"] = comp_note
                    if p.get("id"):
                        item_dict["id"] = p["id"]
                    if p.get("notice"):
                        item_dict["notice"] = p["notice"]
                    if p.get("hall_of_shame"):
                        item_dict["hall_of_shame"] = p["hall_of_shame"]
                    ranked_items.append(item_dict)

        # Include any unexpected commands present in JSON exports only when puzzle has no configured entries
        if not cfgs:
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

    configured_hkeys = {
        f"{p['day']}:{p['part']}:{_entry_key(p)}" for p in config["puzzles"]
    }
    history = {k: v for k, v in history.items() if k in configured_hkeys}
    save_history(history)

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

    hall_of_shame_list = update_hall_of_shame(puzzles_out, repos_out, generated_at)

    state = {
        "generated_at": generated_at,
        "environment": {
            "runner": runner,
            "os": get_os_pretty_name(),
            "kernel": kernel,
            "cpu": cpu,
            "cores": os.cpu_count() or 0,
            "memory": get_memory_gib(),
            "toolchains": versions,
        },
        "repos": repos_out,
        "puzzles": puzzles_out,
        "hall_of_shame": hall_of_shame_list,
    }

    state_path = RESULTS_DIR / "state.json"
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"[state] Wrote {state_path}")
    return state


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
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help="Only build and benchmark submissions whose tracked files or build config changed",
    )
    parser.add_argument(
        "--entry",
        type=str,
        help="Force-benchmark only entries whose id or label matches this substring (case-insensitive)",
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
    benchmarked_entries: set[tuple[int, int, str]] = set()
    entry_source_states: dict[tuple[int, int, str], dict[str, str]] = {}
    existing_history = load_history() if args.changed_only else {}
    state_file = RESULTS_DIR / "state.json"
    prev_state = (
        json.loads(state_file.read_text(encoding="utf-8"))
        if (args.changed_only or args.entry) and state_file.exists()
        else None
    )
    cur_versions = get_tool_versions() if args.changed_only else {}
    entry_filter = args.entry.strip().lower() if args.entry else ""
    any_failure = False

    for (day, part) in sorted(grouped.keys()):
        entries = grouped[(day, part)]
        print(f"\n=== Day {day} Part {part} ===")

        active_entries: list[dict[str, Any]] = []
        active_labels: set[str] = set()
        for entry in entries:
            if entry.get("disqualified"):
                reason = entry.get("disqualified_reason", "disqualified")
                print(f"[skip] {entry['label']}: DISQUALIFIED ({reason})")
                verified_outputs.pop((day, part, entry["label"]), None)
            else:
                active_labels.add(entry["label"])
                src_state = get_entry_source_state(entry, repo_info)
                entry_source_states[(day, part, entry["label"])] = src_state
                if entry_filter:
                    matched = (
                        entry_filter in _entry_key(entry).lower()
                        or entry_filter in entry["label"].lower()
                    )
                    if not matched:
                        print(f"[skip] {entry['label']}: filtered out by --entry")
                        prev_err = _find_prev_error(
                            prev_state, day, part, entry["contestant"], entry["language"]
                        )
                        if prev_err:
                            error_entries[(day, part, entry["label"])] = prev_err.get(
                                "reason", "Verify failed"
                            )
                        continue
                    print(f"[queue] {entry['label']}: forced by --entry")
                elif args.changed_only:
                    needed, reason, preserved_err = entry_needs_benchmark(
                        entry,
                        repo_info,
                        existing_history,
                        prev_state,
                        cur_versions,
                        src_state,
                    )
                    if not needed:
                        print(f"[skip] {entry['label']}: {reason}")
                        if preserved_err:
                            error_entries[(day, part, entry["label"])] = preserved_err
                        continue
                    print(f"[queue] {entry['label']}: {reason}")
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
        tmp_json = CACHE_ROOT / f"hf_tmp_d{day}_p{part}.json"

        hf_cmd = [
            "hyperfine",
            "--warmup",
            str(args.warmup),
            "--min-runs",
            str(args.runs),
            "--export-markdown",
            str(md_out),
            "--export-json",
            str(tmp_json),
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
        merge_hyperfine_json(json_out, tmp_json, active_labels)
        for entry, _, _ in verified_for_puzzle:
            benchmarked_entries.add((day, part, entry["label"]))

    if not args.build_only:
        save_verified_outputs(verified_outputs)
    if not args.build_only and not args.check_only:
        state = write_state_json(
            config,
            repo_info,
            verified_outputs,
            error_entries,
            benchmarked_entries,
            entry_source_states,
        )
        generate_summary(state)

    if any_failure and not args.allow_entry_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
