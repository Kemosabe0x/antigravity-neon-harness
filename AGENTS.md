# antigravity-neon-harness Contract

## Proof commands
- `pytest -q`
- `python3 scripts/doctor.py --repo .`
- Global audit: `python3 scripts/doctor.py --repo . --check-global`

## Done means
- Both proof commands (`pytest -q` and `python3 scripts/doctor.py --repo .`) exit 0 with the last 20 lines of actual output pasted.
- Runtime scripts under `scripts/` and `.agents/hooks/` use Python 3.11+ standard library only (zero third-party runtime imports).
- All tests are deterministic and isolate filesystem state with `tmp_path`.
- `.agents/hooks.json` and `.agents/hooks/no_done_while_red.py` stay byte-for-byte mirrored with `templates/repo/.agents/`.

## Ownership
- `templates/` — global and repo starter templates (`GEMINI.md`, `verifier.md`, `SKILL.md`, `AGENTS.md.template`, `HANDOFF.md.template`, `.agents/`).
- `scripts/` — `install.py` and `doctor.py` CLI tools (stdlib-only).
- `.agents/` — live repository Stop hook mirror and `hooks.json`.
- `tests/` — deterministic pytest suites covering Stop hook, doctor lint rules, and installer behavior.

## Never
- Run `git push` or destructive deletes without explicit human approval.
- Overwrite existing global or repo config files without creating a timestamped `.bak` backup first.
- Add third-party runtime dependencies to `scripts/` or `.agents/hooks/`.
- Delete tests, skip checks, or loosen assertions to make a suite pass.
