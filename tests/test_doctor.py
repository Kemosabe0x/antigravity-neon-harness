"""Deterministic tmp_path tests for scripts/doctor.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCTOR_SCRIPT = REPO_ROOT / "scripts" / "doctor.py"


def _run_doctor(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(DOCTOR_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=10,
    )


def _make_healthy_repo(repo: Path) -> None:
    hooks_dir = repo / ".agents" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook = hooks_dir / "no_done_while_red.py"
    hook.write_text("#!/usr/bin/env python3\nprint('{}')\n", encoding="utf-8")
    hook.chmod(0o755)
    (repo / ".agents" / "hooks.json").write_text(
        json.dumps(
            {
                "no-done-while-red": {
                    "Stop": [
                        {
                            "type": "command",
                            "command": "python3 ./hooks/no_done_while_red.py",
                            "timeout": 300,
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".agents/.last_failure_hash\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("# Repo Contract\n\nShort and clean.\n", encoding="utf-8")


def test_healthy_repo_exits_zero(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "doctor: 0 errors, 0 warnings" in proc.stdout


def test_retired_tool_names_in_repo_and_global(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    agent_dir = repo / ".agents" / "agents"
    agent_dir.mkdir(parents=True)
    (agent_dir / "bad.md").write_text(
        "---\nname: bad\ntools:\n  - view_file\n  - write_to_file\n  - replace_file_content\n---\n",
        encoding="utf-8",
    )
    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 1
    assert "[ERROR] [retired-tool-name]" in proc.stdout
    for tool in ("view_file", "write_to_file", "replace_file_content"):
        assert tool in proc.stdout

    global_dir = tmp_path / "gemini"
    g_agents = global_dir / "config" / "agents"
    g_agents.mkdir(parents=True)
    (g_agents / "reviewer.md").write_text("Use view_file to inspect.\n", encoding="utf-8")
    (global_dir / "GEMINI.md").write_text("# Global\n", encoding="utf-8")
    g_proc = _run_doctor("--check-global", "--global-dir", str(global_dir))
    assert g_proc.returncode == 1
    assert "[ERROR] [retired-tool-name]" in g_proc.stdout
    assert "view_file" in g_proc.stdout


def test_broken_relative_hook_path(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    (repo / ".agents" / "hooks.json").write_text(
        json.dumps(
            {
                "no-done-while-red": {
                    "Stop": [
                        {
                            "type": "command",
                            "command": "python3 .agents/hooks/no_done_while_red.py",
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 1
    assert "[ERROR] [broken-hook-path]" in proc.stdout


def test_invalid_stop_schema_nesting(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    (repo / ".agents" / "hooks.json").write_text(
        json.dumps(
            {
                "no-done-while-red": {
                    "Stop": [
                        {
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": "python3 .agents/hooks/no_done_while_red.py",
                                }
                            ]
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 1
    assert "[ERROR] [invalid-stop-schema]" in proc.stdout
    assert "[ERROR] [broken-hook-path]" in proc.stdout


def test_non_executable_hook_and_missing_gitignore(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    hook = repo / ".agents" / "hooks" / "no_done_while_red.py"
    hook.chmod(0o644)
    (repo / ".gitignore").unlink()

    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 1
    assert "[ERROR] [non-executable-hook]" in proc.stdout
    assert "[ERROR] [missing-gitignore-entry]" in proc.stdout


def test_oversized_agents_and_gemini_warn_and_strict(tmp_path: Path) -> None:
    big = " ".join(["word"] * 2501)

    repo = tmp_path / "repo"
    _make_healthy_repo(repo)
    (repo / "AGENTS.md").write_text(big, encoding="utf-8")

    proc = _run_doctor("--repo", str(repo))
    assert proc.returncode == 0
    assert "[WARN] [oversized-context-file]" in proc.stdout
    assert "doctor: 0 errors, 1 warnings" in proc.stdout

    strict_proc = _run_doctor("--repo", str(repo), "--strict")
    assert strict_proc.returncode == 1

    global_dir = tmp_path / "gemini"
    global_dir.mkdir(parents=True)
    (global_dir / "GEMINI.md").write_text(big, encoding="utf-8")
    g_proc = _run_doctor("--check-global", "--global-dir", str(global_dir))
    assert g_proc.returncode == 0
    assert "[WARN] [oversized-context-file]" in g_proc.stdout
    g_strict = _run_doctor("--check-global", "--global-dir", str(global_dir), "--strict")
    assert g_strict.returncode == 1
