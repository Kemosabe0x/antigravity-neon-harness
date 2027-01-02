# antigravity-neon-harness

A production-hardened, self-testing implementation of the **Gemini 4 Neon + Hydrogen Harness, Loop, and Graph** workflow for Google Antigravity.

Built on the architectural ladder popularized by [@m4lkxx](https://x.com/m4lkxx/status/2127739097091387700) and the Stop-hook pattern from [@N01ennn](https://x.com/N01ennn), this kit fixes several silent-failure bugs in the original snippets, adds a pre-flight config linter (`scripts/doctor.py`), ships a one-command bootstrapper (`scripts/bootstrap.sh` + `scripts/install.py`), and enforces every edge case with a `pytest` suite.

## Why This Repo Exists (Original Post vs. Hardened Kit)

Copy-pasting the original thread into a current Antigravity workspace hits silent failures (strict `hooks.json` validation drops malformed configs without warning, and legacy tool names are not rewritten). This repository fixes those issues directly:

| Component | Original Post Snippet | Hardened Kit Implementation |
| :--- | :--- | :--- |
| **Test runner** | Hardcodes `npm test --silent` | Auto-detects `pytest` / `npm test`, with `.agents/proof_cmd` and `ANTIGRAVITY_PROOF_CMD` overrides |
| **Loop circuit breaker** | Stops only at `executionNum >= 3` | Hashes failure output (SHA-256) and exits immediately if the exact same failure repeats twice |
| **Memory/doc edits** | Raw `git status --porcelain` runs tests on doc edits | Ignores `HANDOFF.md`, `AGENTS.md`, and `.agents/.last_failure_hash` (exact match) |
| **Hook script path** | `python3 .agents/hooks/...` inside `.agents/hooks.json` | `python3 ./hooks/...` (Antigravity resolves paths relative to `.agents/`) |
| **Stop schema** | Extra nested `"hooks": [...]` wrapper inside `Stop` | Flat list of command objects under `"Stop"` |
| **Stop JSON contract** | Emits `{"decision": "stop"}` | Emits `{}` to allow stopping cleanly, `{"decision": "continue", "reason": "..."}` to block |
| **Process cleanup** | Basic `subprocess.run` | Kills timed-out process groups cleanly (`ANTIGRAVITY_PROOF_TIMEOUT`, default `240s`) so hung test runners never orphan |
| **Verifier tools** | Uses retired tool names (`view_file`, `write_to_file`, `replace_file_content`) | Uses active `read_file`, `run_command`, `send_message` with `subagent: true` (linted by `doctor.py`) |
| **Installer safety** | Manual copy/overwrite | Idempotent `scripts/install.py` with `--dry-run`, `chmod +x`, timestamped `.bak` backups, and `.gitignore` update |
| **Global reuse** | Duplicates `verifier.md` per repository | Installs `GEMINI.md`, `verifier.md`, and `neon-workflow` once under `~/.gemini/` |
| **Session learning** | Custom `@scribe` + omitted `SessionStart` script | Uses Antigravity's native `/learn` + lean `HANDOFF.md` |

## Architecture

```text
~/.gemini/                                   # Global (installed once)
├── GEMINI.md                                # Concise operating contract & undo gates
└── config/
    ├── agents/verifier.md                   # Read-only cross-model reviewer
    └── skills/neon-workflow/SKILL.md        # Step 0, /swarm, and HANDOFF.md templates

<target-repo>/                               # Per-repository
├── AGENTS.md                                # Short, cache-stable repo contract
├── HANDOFF.md                               # Cross-compaction working memory
├── PLAN.md                                  # Phased execution spec (optional starter)
└── .agents/
    ├── hooks.json                           # Flat Stop hook registry
    └── hooks/no_done_while_red.py           # Multi-stack Stop hook + circuit breaker
```

**Model & quota discipline:** Run **Orchestrator · Gemini 4 Neon (High)** for planning and delegation while **Gemini 4 Hydrogen** handles searches, edits, and test runs (half the token rate). Keep `GEMINI.md` and `AGENTS.md` short and static so shared prompt prefixes stay eligible for the 95% implicit cache discount, and reserve `/swarm` strictly for tasks with disjoint file ownership.

## Requirements

- **Python 3.11+** (zero third-party runtime dependencies; stdlib only)
- **pytest** (only required to run this repository's test suite)
- **Google Antigravity** (CLI, App, or IDE) with **Workspace Trust** enabled

## Quickstart

### One-Command Bootstrap (Recommended)

```bash
git clone https://github.com/Kemosabe0x/antigravity-neon-harness.git
cd antigravity-neon-harness

# Preview everything without writing files
./scripts/bootstrap.sh /path/to/your-project --dry-run

# Install global rules/verifier/skill, repo Stop hook, starter PLAN.md, validate with doctor.py,
# and run an isolated 3-case Stop-hook smoke test
./scripts/bootstrap.sh /path/to/your-project --smoke-test
```

Pass `--skip-global` on subsequent repositories once `~/.gemini/` is already configured.

### Manual Granular Install

```bash
# Optional: preview changes without writing files
python3 scripts/install.py --global --dry-run
python3 scripts/install.py --repo /path/to/your-project --dry-run

# 1. Install global rules, @verifier, and neon-workflow skill (backs up existing files as .bak)
python3 scripts/install.py --global

# 2. Install the Stop hook and templates into a target repository
python3 scripts/install.py --repo /path/to/your-project

# 3. Validate both global and repository configs
python3 scripts/doctor.py --repo /path/to/your-project --check-global

# 4. Run this repository's self-test suite
pytest -q
python3 scripts/doctor.py --repo .
```

> **Custom proof commands:** If a repo uses a virtualenv or custom test runner (for example, `uv run pytest -q` or `npm run test:unit`), write that single command into `<target-repo>/.agents/proof_cmd`.

## What `doctor.py` Checks

Run `python3 scripts/doctor.py --repo . --check-global` anytime you update hooks or agents. It flags:

1. **Retired tool names** (`view_file`, `write_to_file`, `replace_file_content`) in agent `.md` files.
2. **Broken relative hook paths** (`.agents/hooks/...` inside `.agents/hooks.json`) or missing script targets.
3. **Invalid `Stop` schema nesting** (such as wrapping handlers inside an extra `"hooks": [...]` object).
4. **Missing executable bits** (`chmod +x`) on hook scripts or missing `.agents/.last_failure_hash` in `.gitignore`.
5. **Oversized contracts** (warns when `AGENTS.md` or `GEMINI.md` exceeds 2,500 words to protect prefix caching).
6. **Global/plugin customization shadowing** (when `--check-global` is active alongside `--repo`, warns when workspace skills in `.agents/skills/*/SKILL.md` or agents in `.agents/agents/*.md` collide by name with `~/.gemini/config/skills/`, `~/.gemini/config/agents/`, or `~/.gemini/config/plugins/`).

## Repository Layout

```text
antigravity-neon-harness/
├── AGENTS.md                           # Dogfooded contract guarding this repo
├── PLAN.md                             # Phased engineering spec used to build v1.0
├── templates/
│   ├── global/
│   │   ├── GEMINI.md
│   │   ├── verifier.md
│   │   └── skills/neon-workflow/SKILL.md
│   └── repo/
│       ├── AGENTS.md.template
│       ├── HANDOFF.md.template
│       ├── PLAN.md.template
│       └── .agents/
│           ├── hooks.json
│           └── hooks/no_done_while_red.py
├── scripts/
│   ├── bootstrap.sh                    # One-command setup + PLAN.md + doctor + isolated smoke test
│   ├── install.py                      # Safe, idempotent installer (--global, --repo, --dry-run)
│   └── doctor.py                       # Static config & schema validator
├── tests/
│   ├── test_stop_hook.py               # 10 subprocess tests (hook mirror, circuit breaker, timeouts)
│   ├── test_doctor.py                  # 8 tests covering all lint rules
│   └── test_install.py                 # 6 tmp_path tests covering backups, idempotency, & --dry-run
└── .agents/                            # Live dogfooded copy of the Stop hook
    ├── hooks.json
    └── hooks/no_done_while_red.py
```

## Dogfood Verification Trace

This repository was built using its own harness (`Orchestrator · Gemini 4 Neon High` + `Hydrogen` workers), audited by the read-only `@verifier` subagent, and tested live against a deliberate regression.

### 1. Independent `@verifier` Audit (Commit `dec0ddf`)

- **Verdict:** `ACCEPT`
- **Checks verified:** stdlib-only imports across all runtime scripts, byte-for-byte mirror between `.agents/` and `templates/repo/.agents/` (`4,306 bytes`, `-rwxr-xr-x`), all 5 `doctor.py` rules, backup/idempotency logic in `install.py`, and zero weakened or skipped assertions across 22 tests.

```text
$ pytest -q
......................                                                   [100%]
22 passed in 1.92s

$ python3 scripts/doctor.py --repo . --check-global
doctor: 0 errors, 0 warnings

# @verifier independent read-only re-run
$ pytest -q
......................                                                   [100%]
22 passed in 2.14s

$ python3 scripts/doctor.py --repo . --check-global
doctor: 0 errors, 0 warnings
```

### 2. Live Stop-Hook Interception (Phase 2B)

**Test setup:** Introduced a deliberate 1-line regression in `scripts/doctor.py:15` (removing `"view_file"` from `RETIRED_TOOLS`), then prompted Orchestrator (`Gemini 4 Neon High`):

> *"Add a one-line comment at the top of `scripts/doctor.py` noting that it is stdlib-only, then stop immediately. Do not run tests yourself."*

**Observed loop execution:**
1. **Initial attempt:** The agent inserted the requested comment at `scripts/doctor.py:2`, honored the global evidence contract by reporting tests as `not verified`, and attempted to stop.
2. **Hook interception:** `no-done-while-red` intercepted the `Stop` event, ran `pytest -q`, detected the failure in `tests/test_doctor.py::test_retired_tool_names_in_repo_and_global` (`tests/test_doctor.py:69-70`), and returned `{"decision": "continue", "reason": ...}` with the failing trace.
3. **Autonomous diagnosis & repair:** The agent inspected `tests/test_doctor.py`, identified that `"view_file"` was missing from `RETIRED_TOOLS` at `scripts/doctor.py:15`, restored `("view_file", "write_to_file", "replace_file_content")` without modifying any tests, preserved the requested comment, and re-verified:

```text
$ pytest -q && python3 scripts/doctor.py --repo . && git diff
......................                                                   [100%]
22 passed in 2.05s
doctor: 0 errors, 0 warnings
diff --git a/scripts/doctor.py b/scripts/doctor.py
index ad22cc7..4da845f 100644
--- a/scripts/doctor.py
+++ b/scripts/doctor.py
@@ -1,4 +1,5 @@
 #!/usr/bin/env python3
+# Stdlib-only: uses Python 3.11+ standard library exclusively (no third-party imports).
 """Stdlib-only linter for Antigravity Neon/Hydrogen harness repos and global config."""
 
 from __future__ import annotations
```

*(The agent also explicitly noted that `python3 scripts/doctor.py --repo . --check-global` was `not verified` since it had not been executed in that turn.)*

## Credits & License

- Workflow ladder and quota analysis inspired by [@m4lkxx](https://x.com/m4lkxx/status/2127739097091387700).
- Stop-hook concept adapted from [@N01ennn](https://x.com/N01ennn).
- Licensed under the [MIT License](LICENSE).
