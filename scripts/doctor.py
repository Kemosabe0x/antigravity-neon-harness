#!/usr/bin/env python3
"""Stdlib-only linter for Antigravity Neon/Hydrogen harness repos and global config."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RETIRED_TOOLS = ("view_file", "write_to_file", "replace_file_content")
RETIRED_TOOL_RE = re.compile(r"\b(" + "|".join(re.escape(t) for t in RETIRED_TOOLS) + r")\b")
BROKEN_HOOK_PATH_RE = re.compile(r"\.agents[/\\]hooks[/\\]")
REL_HOOK_SCRIPT_RE = re.compile(r"\./hooks/([^\s\"'`;|&]+)")

DEFAULT_MAX_WORDS = 2500
GITIGNORE_REQUIRED = ".agents/.last_failure_hash"
GITIGNORE_ACCEPTED = frozenset({
    ".agents/.last_failure_hash",
    "/.agents/.last_failure_hash",
    ".agents/",
    "/.agents/",
    ".agents",
    "/.agents",
    ".agents/*",
    "/.agents/*",
})


@dataclass(frozen=True)
class Finding:
    level: str  # "ERROR" or "WARN"
    rule: str
    path: str
    message: str

    def format(self) -> str:
        return f"[{self.level}] [{self.rule}] {self.path}: {self.message}"


def _has_agent_frontmatter(text: str) -> bool:
    if not text.startswith("---"):
        return False
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            return False
        if re.match(r"^(tools|subagent)\s*:", stripped):
            return True
    return False


def _scan_agent_md(path: Path, findings: list[Finding]) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        findings.append(Finding("ERROR", "unreadable-file", str(path), str(exc)))
        return

    found: list[str] = []
    for match in RETIRED_TOOL_RE.finditer(text):
        tool = match.group(1)
        if tool not in found:
            found.append(tool)
    for tool in found:
        findings.append(
            Finding(
                "ERROR",
                "retired-tool-name",
                str(path),
                f"references retired tool `{tool}`; replace with current tool name",
            )
        )


def _check_word_count(path: Path, max_words: int, findings: list[Finding]) -> None:
    if not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        findings.append(Finding("ERROR", "unreadable-file", str(path), str(exc)))
        return
    count = len(text.split())
    if count > max_words:
        findings.append(
            Finding(
                "WARN",
                "oversized-context-file",
                str(path),
                f"{count} words exceeds budget of {max_words} words",
            )
        )


def _check_command_entry(
    entry: Any,
    hooks_json: Path,
    hooks_dir: Path,
    findings: list[Finding],
    *,
    label: str,
) -> None:
    if not isinstance(entry, dict):
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                f"{label} entry must be an object",
            )
        )
        return

    if "hooks" in entry:
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                f"{label} contains nested `hooks` wrapper; use a flat list of command objects",
            )
        )
        nested = entry.get("hooks")
        if isinstance(nested, list):
            for idx, sub in enumerate(nested):
                if isinstance(sub, dict) and isinstance(sub.get("command"), str):
                    _check_command_string(sub["command"], hooks_json, hooks_dir, findings)
        return

    if "type" not in entry or not isinstance(entry.get("type"), str) or not entry["type"].strip():
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                f"{label} entry missing non-empty string `type`",
            )
        )

    command = entry.get("command")
    if not isinstance(command, str) or not command.strip():
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                f"{label} entry missing non-empty string `command`",
            )
        )
        return

    _check_command_string(command, hooks_json, hooks_dir, findings)


def _check_command_string(
    command: str,
    hooks_json: Path,
    hooks_dir: Path,
    findings: list[Finding],
) -> None:
    if BROKEN_HOOK_PATH_RE.search(command):
        findings.append(
            Finding(
                "ERROR",
                "broken-hook-path",
                str(hooks_json),
                f"command `{command}` uses `.agents/hooks/...`; use `./hooks/...` relative to .agents/",
            )
        )
    for match in REL_HOOK_SCRIPT_RE.finditer(command):
        script_rel = match.group(1)
        script_path = hooks_dir / script_rel
        if not script_path.is_file():
            findings.append(
                Finding(
                    "ERROR",
                    "missing-hook-script",
                    str(hooks_json),
                    f"referenced hook script `{script_path}` does not exist",
                )
            )


def _check_hooks_json(hooks_json: Path, hooks_dir: Path, findings: list[Finding]) -> None:
    if not hooks_json.is_file():
        return
    try:
        data = json.loads(hooks_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(Finding("ERROR", "invalid-hooks-json", str(hooks_json), str(exc)))
        return

    if not isinstance(data, dict):
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                "top-level hooks.json value must be an object mapping hook group names to event configs",
            )
        )
        return

    if "Stop" in data:
        findings.append(
            Finding(
                "ERROR",
                "invalid-stop-schema",
                str(hooks_json),
                "top-level `Stop` key found; wrap events under a named hook group object",
            )
        )
        top_stop = data["Stop"]
        if isinstance(top_stop, list):
            for idx, item in enumerate(top_stop):
                _check_command_entry(item, hooks_json, hooks_dir, findings, label=f"Stop[{idx}]")
        elif isinstance(top_stop, dict) and isinstance(top_stop.get("hooks"), list):
            for item in top_stop["hooks"]:
                if isinstance(item, dict) and isinstance(item.get("command"), str):
                    _check_command_string(item["command"], hooks_json, hooks_dir, findings)

    for group_name, events in data.items():
        if group_name == "Stop":
            continue
        if not isinstance(events, dict):
            findings.append(
                Finding(
                    "ERROR",
                    "invalid-stop-schema",
                    str(hooks_json),
                    f"hook group `{group_name}` must map event names to lists of command objects",
                )
            )
            continue
        for event_name, handlers in events.items():
            if not isinstance(handlers, list):
                findings.append(
                    Finding(
                        "ERROR",
                        "invalid-stop-schema",
                        str(hooks_json),
                        f"`{group_name}.{event_name}` must be a list of command objects",
                    )
                )
                if isinstance(handlers, dict) and isinstance(handlers.get("hooks"), list):
                    for item in handlers["hooks"]:
                        if isinstance(item, dict) and isinstance(item.get("command"), str):
                            _check_command_string(item["command"], hooks_json, hooks_dir, findings)
                continue
            for idx, entry in enumerate(handlers):
                _check_command_entry(
                    entry,
                    hooks_json,
                    hooks_dir,
                    findings,
                    label=f"{group_name}.{event_name}[{idx}]",
                )


def _check_executable_hooks(hooks_dir: Path, findings: list[Finding]) -> None:
    if not hooks_dir.is_dir():
        return
    for entry in sorted(hooks_dir.iterdir()):
        if entry.name.startswith(".") or entry.name == "__pycache__":
            continue
        if not entry.is_file():
            continue
        mode = entry.stat().st_mode
        if not (mode & 0o111):
            findings.append(
                Finding(
                    "ERROR",
                    "non-executable-hook",
                    str(entry),
                    "hook script is not executable (run `chmod +x`)",
                )
            )


def _check_gitignore(repo: Path, findings: list[Finding]) -> None:
    agents_dir = repo / ".agents"
    if not agents_dir.is_dir():
        return
    gitignore = repo / ".gitignore"
    if not gitignore.is_file():
        findings.append(
            Finding(
                "ERROR",
                "missing-gitignore-entry",
                str(gitignore),
                f".gitignore missing required entry `{GITIGNORE_REQUIRED}`",
            )
        )
        return
    try:
        lines = gitignore.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        findings.append(Finding("ERROR", "unreadable-file", str(gitignore), str(exc)))
        return

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped in GITIGNORE_ACCEPTED:
            return
    findings.append(
        Finding(
            "ERROR",
            "missing-gitignore-entry",
            str(gitignore),
            f"missing uncommented entry `{GITIGNORE_REQUIRED}`",
        )
    )


def _iter_md_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    try:
        return sorted(p for p in directory.iterdir() if p.is_file() and p.suffix == ".md")
    except OSError:
        return []


def check_repo(repo: Path, max_words: int = DEFAULT_MAX_WORDS) -> list[Finding]:
    findings: list[Finding] = []
    agents_dir = repo / ".agents"
    hooks_dir = agents_dir / "hooks"
    hooks_json = agents_dir / "hooks.json"

    for agent_dir in (
        repo / ".agents" / "agents",
        repo / "agents",
        repo / "templates" / "global" / "agents",
    ):
        for md in _iter_md_files(agent_dir):
            _scan_agent_md(md, findings)

    templates_global = repo / "templates" / "global"
    for md in _iter_md_files(templates_global):
        try:
            text = md.read_text(encoding="utf-8")
        except OSError as exc:
            findings.append(Finding("ERROR", "unreadable-file", str(md), str(exc)))
            continue
        if _has_agent_frontmatter(text):
            _scan_agent_md(md, findings)

    _check_hooks_json(hooks_json, hooks_dir, findings)
    _check_executable_hooks(hooks_dir, findings)
    _check_gitignore(repo, findings)
    _check_word_count(repo / "AGENTS.md", max_words, findings)
    return findings


def _extract_frontmatter_name(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            return None
        match = re.match(r"^name\s*:\s*(.+?)\s*$", stripped)
        if match:
            val = match.group(1)
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            val = val.strip()
            return val or None
    return None


def _collect_skills(skills_dir: Path) -> list[tuple[str, Path]]:
    if not skills_dir.is_dir():
        return []
    try:
        entries = sorted(skills_dir.iterdir())
    except OSError:
        return []
    skills: list[tuple[str, Path]] = []
    for entry in entries:
        try:
            if not entry.is_dir():
                continue
            skill_md = entry / "SKILL.md"
            if not skill_md.is_file():
                continue
        except OSError:
            continue
        name = _extract_frontmatter_name(skill_md) or entry.name
        skills.append((name, skill_md))
    return skills


def _collect_agents(agents_dir: Path) -> list[tuple[str, Path]]:
    agents: list[tuple[str, Path]] = []
    for md in _iter_md_files(agents_dir):
        name = _extract_frontmatter_name(md) or md.stem
        agents.append((name, md))
    return agents


def _collect_global_targets(
    global_dir: Path,
) -> tuple[dict[str, list[tuple[str, Path]]], dict[str, list[tuple[str, Path]]]]:
    global_skills: dict[str, list[tuple[str, Path]]] = {}
    global_agents: dict[str, list[tuple[str, Path]]] = {}

    # Access subdirectories directly; avoid listing global_dir/config itself.
    for name, path in _collect_skills(global_dir / "config" / "skills"):
        global_skills.setdefault(name, []).append(("global skill", path))
    for name, path in _collect_agents(global_dir / "config" / "agents"):
        global_agents.setdefault(name, []).append(("global agent", path))

    plugins_dir = global_dir / "config" / "plugins"
    if plugins_dir.is_dir():
        try:
            plugin_entries = sorted(plugins_dir.iterdir())
        except OSError:
            plugin_entries = []
        for plugin_dir in plugin_entries:
            try:
                if not plugin_dir.is_dir():
                    continue
            except OSError:
                continue
            for name, path in _collect_skills(plugin_dir / "skills"):
                global_skills.setdefault(name, []).append(("plugin skill", path))
            for name, path in _collect_agents(plugin_dir / "agents"):
                global_agents.setdefault(name, []).append(("plugin agent", path))

    return global_skills, global_agents


def check_shadowing(repo: Path, global_dir: Path) -> list[Finding]:
    workspace_skills = _collect_skills(repo / ".agents" / "skills")
    workspace_agents = _collect_agents(repo / ".agents" / "agents")
    if not workspace_skills and not workspace_agents:
        return []

    global_skills, global_agents = _collect_global_targets(global_dir)
    findings: list[Finding] = []

    for name, ws_path in workspace_skills:
        for source_label, target_path in global_skills.get(name, []):
            if ws_path.resolve() == target_path.resolve():
                continue
            findings.append(
                Finding(
                    "WARN",
                    "shadowed-skill",
                    str(ws_path),
                    f"workspace skill `{name}` shadows {source_label} `{target_path}`",
                )
            )

    for name, ws_path in workspace_agents:
        for source_label, target_path in global_agents.get(name, []):
            if ws_path.resolve() == target_path.resolve():
                continue
            findings.append(
                Finding(
                    "WARN",
                    "shadowed-agent",
                    str(ws_path),
                    f"workspace agent `{name}` shadows {source_label} `{target_path}`",
                )
            )

    return findings


def check_global(global_dir: Path, max_words: int = DEFAULT_MAX_WORDS) -> list[Finding]:
    findings: list[Finding] = []
    # Check specific subdirectories directly; avoid listing global_dir/config itself.
    for agent_dir in (global_dir / "config" / "agents", global_dir / "agents"):
        for md in _iter_md_files(agent_dir):
            _scan_agent_md(md, findings)

    _check_word_count(global_dir / "GEMINI.md", max_words, findings)
    return findings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lint Antigravity harness repositories and global config."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=None,
        help="Path to the repository to lint (defaults to '.' if --check-global is not set).",
    )
    parser.add_argument(
        "--check-global",
        action="store_true",
        help="Audit global Antigravity config under --global-dir (default ~/.gemini).",
    )
    parser.add_argument(
        "--global-dir",
        type=Path,
        default=Path.home() / ".gemini",
        help="Override global config directory (default: ~/.gemini).",
    )
    parser.add_argument(
        "--max-words",
        type=int,
        default=DEFAULT_MAX_WORDS,
        help=f"Word-count threshold for AGENTS.md / GEMINI.md warnings (default: {DEFAULT_MAX_WORDS}).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors (exit code 1).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    repo = args.repo
    if repo is None and not args.check_global:
        repo = Path(".")

    findings: list[Finding] = []
    if repo is not None:
        findings.extend(check_repo(repo, max_words=args.max_words))
    if args.check_global:
        findings.extend(check_global(args.global_dir, max_words=args.max_words))
    if repo is not None and args.check_global:
        findings.extend(check_shadowing(repo, args.global_dir))

    for finding in findings:
        print(finding.format())

    errors = sum(1 for f in findings if f.level == "ERROR")
    warnings = sum(1 for f in findings if f.level == "WARN")
    print(f"doctor: {errors} errors, {warnings} warnings")

    if errors > 0 or (args.strict and warnings > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
