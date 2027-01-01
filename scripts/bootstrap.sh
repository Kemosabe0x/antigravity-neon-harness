#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

TARGET_REPO=""
SKIP_GLOBAL=0
DRY_RUN=0
SMOKE_TEST=0

usage() {
  cat <<USAGE
Usage: $(basename "$0") <target-repo-path> [options]

Automates Steps 1-4 (global rules/verifier/skill + repo Stop hook), installs a
starter PLAN.md if absent, and validates the configuration with doctor.py.

Options:
  --skip-global   Skip installing global ~/.gemini files (Steps 1-3)
  --dry-run       Preview all actions without modifying any files
  --smoke-test    Run a 3-case isolated Stop-hook verification in a temp repo
  -h, --help      Show this help message
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-global) SKIP_GLOBAL=1; shift ;;
    --dry-run)     DRY_RUN=1; shift ;;
    --smoke-test)  SMOKE_TEST=1; shift ;;
    -h|--help)     usage; exit 0 ;;
    -*)            echo "Error: unknown option '$1'" >&2; usage; exit 1 ;;
    *)
      if [[ -n "$TARGET_REPO" ]]; then
        echo "Error: unexpected extra argument '$1'" >&2
        usage
        exit 1
      fi
      TARGET_REPO="$1"
      shift
      ;;
  esac
done

if [[ -z "$TARGET_REPO" ]]; then
  echo "Error: target repository path is required." >&2
  usage
  exit 1
fi

if [[ ! -d "$TARGET_REPO" ]]; then
  echo "Error: target directory does not exist: $TARGET_REPO" >&2
  exit 1
fi

TARGET_REPO="$(cd "$TARGET_REPO" && pwd)"

# Verify Python 3.11+
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Error: Python 3.11+ is required." >&2
  exit 1
fi

INSTALL_FLAGS=()
if [[ "$DRY_RUN" -eq 1 ]]; then
  INSTALL_FLAGS+=(--dry-run)
fi

echo "==> [1/4] Global harness install (GEMINI.md, @verifier, neon-workflow skill)"
if [[ "$SKIP_GLOBAL" -eq 1 ]]; then
  echo "    Skipped (--skip-global)."
else
  python3 "$REPO_ROOT/scripts/install.py" --global ${INSTALL_FLAGS[@]+"${INSTALL_FLAGS[@]}"}
fi

echo "==> [2/4] Repo harness install (.agents/ Stop hook, AGENTS.md, HANDOFF.md, .gitignore)"
python3 "$REPO_ROOT/scripts/install.py" --repo "$TARGET_REPO" ${INSTALL_FLAGS[@]+"${INSTALL_FLAGS[@]}"}

echo "==> [3/4] Starter PLAN.md"
PLAN_TEMPLATE="$REPO_ROOT/templates/repo/PLAN.md.template"
TARGET_PLAN="$TARGET_REPO/PLAN.md"
if [[ -f "$TARGET_PLAN" ]]; then
  echo "    Preserved existing PLAN.md at $TARGET_PLAN"
elif [[ "$DRY_RUN" -eq 1 ]]; then
  echo "    [dry-run] Would copy $PLAN_TEMPLATE -> $TARGET_PLAN"
else
  cp "$PLAN_TEMPLATE" "$TARGET_PLAN"
  echo "    Installed starter PLAN.md at $TARGET_PLAN"
fi

echo "==> [4/4] Config validation (doctor.py)"
if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "    Skipped during --dry-run."
else
  DOCTOR_ARGS=(--repo "$TARGET_REPO")
  if [[ "$SKIP_GLOBAL" -eq 0 ]]; then
    DOCTOR_ARGS+=(--check-global)
  fi
  python3 "$REPO_ROOT/scripts/doctor.py" "${DOCTOR_ARGS[@]}"
fi

if [[ "$SMOKE_TEST" -eq 1 ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "==> Smoke test skipped during --dry-run."
  else
    echo "==> Running isolated 3-case Stop-hook smoke test..."
    HOOK_SCRIPT="$TARGET_REPO/.agents/hooks/no_done_while_red.py"
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "$TMP_DIR"' EXIT

    git -C "$TMP_DIR" init -q

    # Case 1: Clean tree -> must allow stop ({})
    OUT1="$(printf '{"workspacePaths":["%s"],"executionNum":0}' "$TMP_DIR" | python3 "$HOOK_SCRIPT")"
    [[ "$OUT1" == "{}" ]] || { echo "FAIL Case 1 (clean tree): got $OUT1" >&2; exit 1; }

    # Case 2: Dirty file + red proof command -> must force continue
    touch "$TMP_DIR/app.py"
    OUT2="$(ANTIGRAVITY_PROOF_CMD="python3 -c 'import sys; print(\"ERR: expected 302 got 200\"); sys.exit(1)'" \
      python3 "$HOOK_SCRIPT" <<< "{\"workspacePaths\":[\"$TMP_DIR\"],\"executionNum\":0}")"
    echo "$OUT2" | grep -q '"decision": "continue"' || { echo "FAIL Case 2 (red test): got $OUT2" >&2; exit 1; }

    # Case 3: Identical failure twice -> circuit breaker must allow stop ({})
    OUT3="$(ANTIGRAVITY_PROOF_CMD="python3 -c 'import sys; print(\"ERR: expected 302 got 200\"); sys.exit(1)'" \
      python3 "$HOOK_SCRIPT" <<< "{\"workspacePaths\":[\"$TMP_DIR\"],\"executionNum\":1}")"
    [[ "$OUT3" == "{}" ]] || { echo "FAIL Case 3 (circuit breaker): got $OUT3" >&2; exit 1; }

    echo "    Smoke test passed (clean tree -> {}, red test -> continue, duplicate failure -> {})."
  fi
fi

cat <<NEXT

Bootstrap complete for: $TARGET_REPO

Next steps inside Antigravity:
  1. Open $TARGET_REPO and confirm Workspace Trust is enabled.
  2. Select Orchestrator · Gemini 4 Neon (High).
  3. Verify /hooks shows 'no-done-while-red' and /agents shows 'verifier'.
  4. Edit PLAN.md, record /usage, and launch Phase 1.
NEXT
