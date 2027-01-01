---
name: neon-workflow
description: Use when bootstrapping a repo AGENTS.md or harness setup, executing phased PLAN.md work, invoking standalone @verifier audits, launching a multi-agent /swarm with path ownership, writing a HANDOFF.md before compaction, or running a structured failure-feedback loop.
---

# Neon / Hydrogen Workflow Templates

## 1. Repo Bootstrap (Step 0)
Read the repo. Do not edit any files yet.
Give me:
1. A 10-line map of the codebase.
2. The exact commands that prove the project works — run each once to confirm exit code 0.
3. A draft `AGENTS.md` containing: Proof commands, Done means, Ownership, Never.
Show me the draft before writing it.

## 2. Swarm Brief (Disjoint Paths Only)
/swarm <goal>. Read AGENTS.md first.
Split with zero overlapping files: @<worker1> owns <paths>, @<worker2> owns <paths>.
Workers use Gemini 4 Hydrogen. Assign `@verifier` (read-only) to re-run proof commands and return REJECT feedback to the owning worker.
Freeze any worker's files once `@verifier` posts ACCEPT.
Stop after 2 fix rounds per worker or if the exact same failure repeats twice, then escalate open issues.

## 3. Pre-Compaction Handoff (`HANDOFF.md`)
Write or update `HANDOFF.md` with:
- **goal:** current ticket/objective
- **done:** verified milestones with `path:line`
- **tried:** dead ends and exact failure output
- **next:** exact next file and action
- **never:** protected paths or constraints

## 4. Harness Bootstrap & Custom Proof Runner
Preview first, then install and validate:
```bash
./scripts/bootstrap.sh /path/to/repo --dry-run
./scripts/bootstrap.sh /path/to/repo --smoke-test   # add --skip-global if ~/.gemini is already set up
python3 scripts/doctor.py --repo /path/to/repo --check-global
```
- If a repo uses a custom test runner or virtualenv (e.g. `uv run pytest -q` or `npm run test:unit`), write that single command to `<repo>/.agents/proof_cmd`.
- If `uv tool install pytest` fails in sandbox with `Operation not permitted` on `~/.cache/uv`, retry only that install command outside the sandbox.

## 5. Standalone `@verifier` Audit (Cleanup-Undo / Phase Gate)
Invoke `@verifier` (read-only) with:
- Scope: exact directories/files and governing `PLAN.md` / `AGENTS.md`.
- Checks: verify every `path:line` citation, confirm no weakened assertions or skipped tests, inspect `git ls-files` for accidentally tracked caches (`__pycache__/`, `*.pyc`, `.DS_Store`) or stray copy-paste wrappers, check mirror/permission invariants, and independently re-run all proof commands pasting the last 10–20 lines of raw output.
- Verdict: `ACCEPT` or numbered `REJECT` fixes (max 2 fix rounds before escalating).
