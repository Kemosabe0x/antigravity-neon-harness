---
name: neon-workflow
description: Use when bootstrapping a repo AGENTS.md contract, launching a multi-agent /swarm with path ownership, writing a HANDOFF.md before compaction, or running a structured failure-feedback loop.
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
