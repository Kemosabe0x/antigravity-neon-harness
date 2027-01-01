"""Deterministic tmp_path tests for scripts/install.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SCRIPT = REPO_ROOT / "scripts" / "install.py"
DOCTOR_SCRIPT = REPO_ROOT / "scripts" / "doctor.py"
TEMPLATES_ROOT = REPO_ROOT / "templates"


def _run_install(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=10,
    )


def _run_doctor(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(DOCTOR_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_missing_target_flags_exits_two() -> None:
    proc = _run_install()
    assert proc.returncode == 2


def test_repo_fresh_install_and_doctor_clean(tmp_path: Path) -> None:
    repo = tmp_path / "target_repo"
    proc = _run_install("--repo", str(repo))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    hook = repo / ".agents" / "hooks" / "no_done_while_red.py"
    assert hook.is_file()
    assert hook.stat().st_mode & 0o111
    assert (repo / ".agents" / "hooks.json").is_file()
    assert (repo / "AGENTS.md").is_file()
    assert ".agents/.last_failure_hash" in (repo / ".gitignore").read_text(encoding="utf-8")

    doc = _run_doctor("--repo", str(repo))
    assert doc.returncode == 0, doc.stdout + doc.stderr
    assert "doctor: 0 errors, 0 warnings" in doc.stdout


def test_repo_install_is_idempotent(tmp_path: Path) -> None:
    repo = tmp_path / "target_repo"
    assert _run_install("--repo", str(repo)).returncode == 0
    second = _run_install("--repo", str(repo))
    assert second.returncode == 0, second.stdout + second.stderr

    baks = list(repo.rglob("*.bak"))
    assert baks == []
    lines = (repo / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert lines.count(".agents/.last_failure_hash") == 1


def test_dry_run_makes_no_changes(tmp_path: Path) -> None:
    repo = tmp_path / "dry_repo"
    global_dir = tmp_path / "dry_gemini"

    proc = _run_install("--repo", str(repo), "--global", "--global-dir", str(global_dir), "--dry-run")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "[dry-run]" in proc.stdout
    assert not repo.exists()
    assert not global_dir.exists()


def test_global_install_creates_backup_and_passes_doctor(tmp_path: Path) -> None:
    global_dir = tmp_path / "gemini"
    global_dir.mkdir(parents=True)
    gemini_md = global_dir / "GEMINI.md"
    original_bytes = b"# Original Custom Contract\nKeep me backed up.\n"
    gemini_md.write_bytes(original_bytes)

    proc = _run_install("--global", "--global-dir", str(global_dir))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    backups = list(global_dir.glob("GEMINI.md.*.bak"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == original_bytes
    assert gemini_md.read_bytes() == (TEMPLATES_ROOT / "global" / "GEMINI.md").read_bytes()
    assert (global_dir / "config" / "agents" / "verifier.md").read_bytes() == (
        TEMPLATES_ROOT / "global" / "verifier.md"
    ).read_bytes()
    assert (global_dir / "config" / "skills" / "neon-workflow" / "SKILL.md").read_bytes() == (
        TEMPLATES_ROOT / "global" / "skills" / "neon-workflow" / "SKILL.md"
    ).read_bytes()

    doc = _run_doctor("--check-global", "--global-dir", str(global_dir))
    assert doc.returncode == 0, doc.stdout + doc.stderr
    assert "doctor: 0 errors, 0 warnings" in doc.stdout


def test_repo_preserves_existing_agents_and_backs_up_modified_hooks(tmp_path: Path) -> None:
    repo = tmp_path / "existing_repo"
    agents_dir = repo / ".agents"
    agents_dir.mkdir(parents=True)
    agents_md = repo / "AGENTS.md"
    agents_md.write_text("# Custom Repo Contract\n", encoding="utf-8")
    hooks_json = agents_dir / "hooks.json"
    old_hooks = b'{"old": {}}\n'
    hooks_json.write_bytes(old_hooks)
    (repo / ".gitignore").write_text("node_modules/", encoding="utf-8")  # no trailing newline

    proc = _run_install("--repo", str(repo))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    assert agents_md.read_text(encoding="utf-8") == "# Custom Repo Contract\n"
    baks = list(agents_dir.glob("hooks.json.*.bak"))
    assert len(baks) == 1
    assert baks[0].read_bytes() == old_hooks
    assert hooks_json.read_bytes() == (TEMPLATES_ROOT / "repo" / ".agents" / "hooks.json").read_bytes()
    gitignore_lines = (repo / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert gitignore_lines == ["node_modules/", ".agents/.last_failure_hash"]
