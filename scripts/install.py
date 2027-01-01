#!/usr/bin/env python3
"""Idempotent stdlib-only installer for Antigravity Neon/Hydrogen harness templates."""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

TEMPLATES_ROOT = Path(__file__).resolve().parent.parent / "templates"
GITIGNORE_ENTRY = ".agents/.last_failure_hash"


def _backup_path(dst: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = dst.with_name(f"{dst.name}.{stamp}.bak")
    counter = 1
    while candidate.exists():
        candidate = dst.with_name(f"{dst.name}.{stamp}.{counter}.bak")
        counter += 1
    return candidate


def _ensure_executable(path: Path, *, dry_run: bool) -> None:
    if path.stat().st_mode & 0o111:
        return
    if dry_run:
        print(f"[dry-run] would chmod +x {path}")
        return
    path.chmod(path.stat().st_mode | 0o111)
    print(f"[ok] chmod +x {path}")


def install_file(
    src: Path,
    dst: Path,
    *,
    executable: bool = False,
    dry_run: bool = False,
    preserve_if_exists: bool = False,
) -> None:
    if not src.is_file():
        raise FileNotFoundError(f"Template source not found: {src}")

    if dst.exists():
        if preserve_if_exists:
            print(f"[skip] {dst} already exists (preserving)")
            return
        src_bytes = src.read_bytes()
        dst_bytes = dst.read_bytes()
        if dst_bytes == src_bytes:
            if executable:
                _ensure_executable(dst, dry_run=dry_run)
            print(f"[ok] unchanged: {dst}")
            return
        bak = _backup_path(dst)
        if dry_run:
            print(f"[dry-run] would backup {dst} -> {bak} and update {dst}")
            if executable:
                print(f"[dry-run] would chmod +x {dst}")
            return
        shutil.copy2(dst, bak)
        dst.write_bytes(src_bytes)
        if executable:
            dst.chmod(dst.stat().st_mode | 0o111)
        print(f"[update] backed up {dst} -> {bak} and updated {dst}")
        return

    if dry_run:
        suffix = " (chmod +x)" if executable else ""
        print(f"[dry-run] would create {dst}{suffix}")
        return

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    if executable:
        dst.chmod(dst.stat().st_mode | 0o111)
    print(f"[create] {dst}")


def ensure_gitignore_entry(repo: Path, entry: str = GITIGNORE_ENTRY, *, dry_run: bool = False) -> None:
    gitignore = repo / ".gitignore"
    if gitignore.is_file():
        content = gitignore.read_text(encoding="utf-8")
        lines = [line.strip() for line in content.splitlines() if line.strip() and not line.strip().startswith("#")]
        if entry in lines:
            print(f"[ok] unchanged: {gitignore} (already contains {entry})")
            return
        if dry_run:
            print(f"[dry-run] would append `{entry}` to {gitignore}")
            return
        prefix = "" if (not content or content.endswith("\n")) else "\n"
        gitignore.write_text(f"{content}{prefix}{entry}\n", encoding="utf-8")
        print(f"[update] appended `{entry}` to {gitignore}")
        return

    if dry_run:
        print(f"[dry-run] would create {gitignore} with `{entry}`")
        return
    repo.mkdir(parents=True, exist_ok=True)
    gitignore.write_text(f"{entry}\n", encoding="utf-8")
    print(f"[create] {gitignore} with `{entry}`")


def install_global(global_dir: Path, *, dry_run: bool = False) -> None:
    install_file(
        TEMPLATES_ROOT / "global" / "GEMINI.md",
        global_dir / "GEMINI.md",
        dry_run=dry_run,
    )
    install_file(
        TEMPLATES_ROOT / "global" / "verifier.md",
        global_dir / "config" / "agents" / "verifier.md",
        dry_run=dry_run,
    )
    install_file(
        TEMPLATES_ROOT / "global" / "skills" / "neon-workflow" / "SKILL.md",
        global_dir / "config" / "skills" / "neon-workflow" / "SKILL.md",
        dry_run=dry_run,
    )


def install_repo(repo: Path, *, dry_run: bool = False) -> None:
    install_file(
        TEMPLATES_ROOT / "repo" / ".agents" / "hooks.json",
        repo / ".agents" / "hooks.json",
        dry_run=dry_run,
    )
    install_file(
        TEMPLATES_ROOT / "repo" / ".agents" / "hooks" / "no_done_while_red.py",
        repo / ".agents" / "hooks" / "no_done_while_red.py",
        executable=True,
        dry_run=dry_run,
    )
    install_file(
        TEMPLATES_ROOT / "repo" / "AGENTS.md.template",
        repo / "AGENTS.md",
        dry_run=dry_run,
        preserve_if_exists=True,
    )
    ensure_gitignore_entry(repo, GITIGNORE_ENTRY, dry_run=dry_run)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install Antigravity Neon/Hydrogen harness templates idempotently."
    )
    parser.add_argument(
        "--global",
        dest="install_global",
        action="store_true",
        help="Install global GEMINI.md, verifier.md, and neon-workflow SKILL.md.",
    )
    parser.add_argument(
        "--global-dir",
        type=Path,
        default=Path.home() / ".gemini",
        help="Override target global config directory (default: ~/.gemini).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Install repo .agents/ Stop hook, hooks.json, AGENTS.md, and .gitignore entry.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned changes without modifying the filesystem.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.install_global and args.repo is None:
        parser.error("at least one of --global or --repo is required")

    if args.install_global:
        install_global(args.global_dir, dry_run=args.dry_run)
    if args.repo is not None:
        install_repo(args.repo, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
