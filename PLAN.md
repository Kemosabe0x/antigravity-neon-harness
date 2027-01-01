# PLAN: antigravity-neon-harness (v1.0)


## Objective
Build a production-hardened, self-testing repository implementing the Gemini 4 Neon/Hydrogen Harness + Loop + Graph workflow (crediting @m4lkxx for the architecture and @N01ennn for the Stop hook concept), fixing known silent-failure bugs in the original post.


## Fixed Decisions
Stack: Python 3.11+ standard library only for runtime scripts (scripts/ and .agents/hooks/); pytest for tests. Zero third-party runtime dependencies.
License: MIT.
Scope: Focus on Levels 1–6 + native /learn (omit custom @scribe / SessionStart injection).
Safety: Never run git push, never overwrite existing ~/.gemini/GEMINI.md without creating a timestamped .bak backup, never loosen assertions.


## Target File Structure
AGENTS.md — Short, cache-stable repo contract (Proof commands: pytest -q and python3 scripts/doctor.py --repo .).
templates/global/GEMINI.md — Concise global operating contract.
templates/global/verifier.md — Read-only cross-model reviewer (read_file, run_command, send_message; subagent: true).
templates/global/skills/neon-workflow/SKILL.md — Reusable Step 0, /swarm, and HANDOFF.md playbook.
templates/repo/AGENTS.md.template and templates/repo/HANDOFF.md.template
templates/repo/.agents/hooks.json and templates/repo/.agents/hooks/no_done_while_red.py
scripts/install.py — CLI with --global, --repo <path>, and --dry-run flags. Idempotent, backs up existing files before modifying, sets chmod +x on hooks, updates .gitignore for .agents/.last_failure_hash.
scripts/doctor.py — CLI linter (--repo <path>, --check-global) that detects:
  1. Retired tool names (view_file, write_to_file, replace_file_content) in agent .md files.
  2. Broken relative hook paths (.agents/hooks/... inside .agents/hooks.json instead of ./hooks/...).
  3. Invalid Stop schema nesting (e.g., extra "hooks": [...] wrapper inside Stop).
  4. Non-executable hook scripts or missing .gitignore entry for .agents/.last_failure_hash.
  5. Oversized AGENTS.md / GEMINI.md files (warn above 2,500 words to protect prefix budget).
tests/test_stop_hook.py — Subprocess unit tests covering: clean git tree, doc-only edits (HANDOFF.md/AGENTS.md), failing command (decision: "continue"), duplicate-failure circuit breaker (2nd identical failure returns {}), executionNum >= 3 cutoff, .agents/proof_cmd override, and timeout exit.
tests/test_doctor.py and tests/test_install.py — Temp-dir (tmp_path) tests verifying every lint rule and --dry-run / backup behavior.
README.md — Quickstart, "Original Post vs. Hardened Kit" comparison table, and a placeholder section for the live dogfood verification trace.


## Execution Phases


### Phase 1: Core Implementation & Unit Tests (Single Orchestrator Chat)
1. Scaffold all template files under templates/ and mirror the live Stop hook into .agents/.
2. Write AGENTS.md for this repository.
3. Implement scripts/doctor.py and scripts/install.py.
4. Implement tests/test_stop_hook.py, tests/test_doctor.py, and tests/test_install.py.
5. Run pytest -q and python3 scripts/doctor.py --repo . --check-global.
**Gate:** Both commands exit 0; paste last 20 lines of output.


### Phase 2: Independent Verification & Live Loop Proof
1. Invoke @verifier to audit scripts/, templates/, and tests/, verify all path:line citations, and re-run both proof commands.
2. Intentionally break one check in scripts/doctor.py on a temporary branch (test/live-loop), ask the agent to add a harmless comment and stop, and confirm the live Stop hook intercepts termination and forces a repair.
3. Capture the sanitized terminal + @verifier output for README.md, then delete the temporary branch.
**Gate:** @verifier posts ACCEPT on main.


### Phase 3: Documentation & External Smoke Test
1. Finalize README.md (including the verified dogfood trace and credits).
2. Run python3 scripts/install.py --repo /path/to/HogWash --dry-run first, then apply and run python3 scripts/doctor.py --repo /path/to/HogWash to confirm zero warnings on an external repo.
**Gate:** Human review of git diff before initializing remote and pushing to GitHub.
