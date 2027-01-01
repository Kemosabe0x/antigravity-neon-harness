"""Deterministic subprocess tests for .agents/hooks/no_done_while_red.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_SCRIPT = REPO_ROOT / ".agents" / "hooks" / "no_done_while_red.py"
TEMPLATE_HOOK_SCRIPT = REPO_ROOT / "templates" / "repo" / ".agents" / "hooks" / "no_done_while_red.py"
HOOKS_JSON = REPO_ROOT / ".agents" / "hooks.json"
TEMPLATE_HOOKS_JSON = REPO_ROOT / "templates" / "repo" / ".agents" / "hooks.json"


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("# Contract\n", encoding="utf-8")
    (repo / "HANDOFF.md").write_text("# Handoff\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".agents/.last_failure_hash\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=repo, check=True)


def _run_hook(
    repo: Path,
    event: dict | None = None,
    *,
    env_overrides: dict[str, str] | None = None,
) -> dict:
    payload = event if event is not None else {"workspacePaths": [str(repo)], "executionNum": 0}
    env = os.environ.copy()
    env.pop("ANTIGRAVITY_PROOF_CMD", None)
    env.pop("ANTIGRAVITY_PROOF_TIMEOUT", None)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        [sys.executable, str(HOOK_SCRIPT)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )
    assert proc.returncode == 0, f"stderr: {proc.stderr}\nstdout: {proc.stdout}"
    return json.loads(proc.stdout)


def _set_proof_cmd(repo: Path, cmd: str) -> None:
    proof_file = repo / ".agents" / "proof_cmd"
    proof_file.parent.mkdir(parents=True, exist_ok=True)
    proof_file.write_text(cmd + "\n", encoding="utf-8")


def test_clean_git_tree_allows_stop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    assert _run_hook(repo, env_overrides={"ANTIGRAVITY_PROOF_CMD": "exit 1"}) == {}


def test_doc_only_edits_allow_stop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "HANDOFF.md").write_text("# Updated handoff\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("# Updated contract\n", encoding="utf-8")
    assert _run_hook(repo, env_overrides={"ANTIGRAVITY_PROOF_CMD": "exit 1"}) == {}


def test_agents_prefix_sibling_not_ignored(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "AGENTS.md.template").write_text("# Template\n", encoding="utf-8")
    result = _run_hook(
        repo,
        env_overrides={"ANTIGRAVITY_PROOF_CMD": f"{sys.executable} -c \"print('boom'); raise SystemExit(1)\""},
    )
    assert result["decision"] == "continue"
    assert "boom" in result["reason"]


def test_failing_command_forces_continue_and_writes_hash(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"import sys; sys.stderr.write('assertion failed\\n'); sys.exit(1)\"")

    result = _run_hook(repo)
    assert result["decision"] == "continue"
    assert "assertion failed" in result["reason"]
    hash_file = repo / ".agents" / ".last_failure_hash"
    assert hash_file.is_file()
    assert len(hash_file.read_text(encoding="utf-8").strip()) == 64


def test_duplicate_failure_circuit_breaker(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"print('same error'); raise SystemExit(1)\"")
    hash_file = repo / ".agents" / ".last_failure_hash"

    first = _run_hook(repo)
    assert first["decision"] == "continue"
    assert hash_file.is_file()

    second = _run_hook(repo)
    assert second == {}
    assert not hash_file.exists()


def test_distinct_failure_continues(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"print('error one'); raise SystemExit(1)\"")
    first = _run_hook(repo)
    assert first["decision"] == "continue"

    _set_proof_cmd(repo, f"{sys.executable} -c \"print('error two'); raise SystemExit(1)\"")
    second = _run_hook(repo)
    assert second["decision"] == "continue"
    assert "error two" in second["reason"]


def test_execution_num_cutoff_allows_stop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"print('fail'); raise SystemExit(1)\"")
    hash_file = repo / ".agents" / ".last_failure_hash"
    hash_file.parent.mkdir(parents=True, exist_ok=True)
    hash_file.write_text("stale-hash", encoding="utf-8")

    result = _run_hook(repo, {"workspacePaths": [str(repo)], "executionNum": 3})
    assert result == {}
    assert not hash_file.exists()


def test_proof_cmd_override_passing_allows_stop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"raise SystemExit(0)\"")
    hash_file = repo / ".agents" / ".last_failure_hash"
    hash_file.parent.mkdir(parents=True, exist_ok=True)
    hash_file.write_text("old-hash", encoding="utf-8")

    result = _run_hook(repo)
    assert result == {}
    assert not hash_file.exists()


def test_timeout_exits_cleanly_and_allows_stop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _set_proof_cmd(repo, f"{sys.executable} -c \"import time; time.sleep(5)\"")
    hash_file = repo / ".agents" / ".last_failure_hash"
    hash_file.parent.mkdir(parents=True, exist_ok=True)
    hash_file.write_text("stale-hash", encoding="utf-8")

    start = time.monotonic()
    result = _run_hook(repo, env_overrides={"ANTIGRAVITY_PROOF_TIMEOUT": "0.2"})
    elapsed = time.monotonic() - start

    assert result == {}
    assert not hash_file.exists()
    assert elapsed < 2.0


def test_live_and_template_hook_files_are_in_sync() -> None:
    assert HOOK_SCRIPT.read_bytes() == TEMPLATE_HOOK_SCRIPT.read_bytes()
    assert HOOKS_JSON.read_bytes() == TEMPLATE_HOOKS_JSON.read_bytes()
    assert HOOK_SCRIPT.stat().st_mode & 0o111
    assert TEMPLATE_HOOK_SCRIPT.stat().st_mode & 0o111
