# antigravity-neon-harness

A hardened, self-testing repository implementing the **Gemini 4 Neon/Hydrogen Harness + Loop + Graph** workflow for Antigravity, with zero third-party runtime dependencies (Python 3.11+ standard library only; `pytest` for tests).

## Credits
- Architecture: **@m4lkxx**
- Stop hook concept: **@N01ennn**

## Quickstart

### 1. Run repo checks
```bash
pytest -q
python3 scripts/doctor.py --repo .
```

### 2. Install global operating contract (creates timestamped `.bak` backups)
```bash
python3 scripts/install.py --global --dry-run
python3 scripts/install.py --global
python3 scripts/doctor.py --check-global
```

### 3. Install Stop hook and starter `AGENTS.md` into another repo
```bash
python3 scripts/install.py --repo /path/to/repo --dry-run
python3 scripts/install.py --repo /path/to/repo
python3 scripts/doctor.py --repo /path/to/repo
```

## Original Post vs. Hardened Kit

| Area | Original Post | Hardened Kit |
| --- | --- | --- |
| Stop hook path | Relative `.agents/hooks/...` inside `.agents/hooks.json` | `./hooks/no_done_while_red.py` (resolved relative to `.agents/`) |
| Stop schema | Extra nested `"hooks": [...]` wrapper inside `Stop` | Flat list of command objects under `"Stop"` |
| Infinite failure loops | Retries blindly until max turns | SHA-256 failure tail circuit breaker + `executionNum >= 3` cutoff |
| Doc-only edits | May re-run suite on `AGENTS.md` / `HANDOFF.md` edits | Ignores `HANDOFF.md`, `AGENTS.md`, `.agents/.last_failure_hash` (exact match) |
| Hanging proof command | Can stall the Stop hook | Process-group timeout kill (`ANTIGRAVITY_PROOF_TIMEOUT`, default `240s`) |
| Agent tool names | Retired names (`view_file`, `write_to_file`, `replace_file_content`) | Current names (`read_file`, `run_command`, `send_message`) linted by `doctor.py` |
| Installer safety | Manual copy/overwrite | Idempotent `install.py` with `--dry-run`, `chmod +x`, timestamped `.bak`, `.gitignore` update |
| Runtime dependencies | Implicit | Python 3.11+ stdlib only; `pytest` for unit tests |

## Live Dogfood Verification Trace

_Placeholder: to be populated in Phase 2 after `@verifier` audit and live Stop hook interception test on a temporary branch._
