# antigravity-neon-harness Contract

## Proof commands
- `pytest -q`
- `python3 scripts/doctor.py --repo .`
- `bash -n scripts/bootstrap.sh`
- Global audit: `python3 scripts/doctor.py --repo . --check-global`

## Done means
- Both proof commands (`pytest -q` and `python3 scripts/doctor.py --repo .`) exit 0 with the last 20 lines of actual output pasted.
- `bash -n scripts/bootstrap.sh` exits 0 whenever `scripts/bootstrap.sh` changes.
- Runtime scripts under `scripts/` and `.agents/hooks/` use Python 3.11+ standard library only (zero third-party runtime imports).
- All tests are deterministic and isolate filesystem state with `tmp_path`.
- `.agents/hooks.json` and `.agents/hooks/no_done_while_red.py` stay byte-for-byte mirrored with `templates/repo/.agents/`.
- No cache/OS files (`__pycache__/`, `*.pyc`, `.DS_Store`) or stray copy-paste artifacts (`cat <<'EOF'` wrappers in templates/scripts, markdown-linked URLs inside code fences) are introduced.

## Ownership
- `templates/` — global and repo starter templates (`GEMINI.md`, `verifier.md`, `SKILL.md`, `AGENTS.md.template`, `HANDOFF.md.template`, `PLAN.md.template`, `.agents/`).
- `scripts/` — `install.py` and `doctor.py` CLI tools (stdlib-only) and `bootstrap.sh`.
- `.agents/` — live repository Stop hook mirror and `hooks.json`.
- `tests/` — deterministic pytest suites covering Stop hook, doctor lint rules, and installer behavior.

## Never
- Run `git push` or destructive deletes without explicit human approval.
- Overwrite existing global or repo config files without creating a timestamped `.bak` backup first.
- Edit `templates/global/` without noting whether `~/.gemini/` should be resynced via `python3 scripts/install.py --global`.
- Add third-party runtime dependencies to `scripts/` or `.agents/hooks/`.
- Delete tests, skip checks, or loosen assertions to make a suite pass.
