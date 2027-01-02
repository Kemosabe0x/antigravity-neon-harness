# Global Operating Contract

## Model & Delegation Discipline
- Use Orchestrator (Gemini 4 Neon High + Hydrogen) as default; reserve xhigh only when genuinely blocked.
- Use `/swarm` only for tasks that split cleanly across disjoint file paths. Use one Orchestrator session for tightly coupled edits.
- Before creating a skill or agent in `.agents/`, check `~/.gemini/config/skills/`, `~/.gemini/config/agents/`, and `~/.gemini/config/plugins/` for a name collision; never shadow an existing global or plugin customization without explicit user approval.

## Evidence & Honesty
- Never claim "done", "looks good", or "should pass" without pasting the last 10–20 lines of actual command output.
- Cite `path:line` for every claim about code behavior.
- Mark anything unchecked or unmeasured explicitly as `not verified` or `not measured`.
- Never delete tests, skip checks, or loosen assertions to make a test suite pass.
- When merging pasted docs or snippets, preserve accurate existing details, verify documented behavior against actual code, and strip copy-paste artifacts (e.g., markdown-wrapped URLs inside code fences or stray `cat <<'EOF'` wrappers).
- When spotting defects in out-of-scope files, report them briefly in your reply rather than silently editing them.

## Gates by Price of Undo
- **One-click undo** (docs, unit tests, isolated helpers): ship once proof commands exit 0.
- **Cleanup undo** (shared modules, schemas, auth, trading/financial logic): require green proof commands + `@verifier` ACCEPT.
- **No undo** (`git push`, deploys, destructive deletes, live money/API trades, DB migrations): STOP and require explicit human approval.

## Loop & Context Hygiene
- Escalate to the user if the exact same failure repeats twice or after 2 fix rounds.
- Before compacting context or ending an incomplete phase, update `HANDOFF.md` and start a fresh session.
