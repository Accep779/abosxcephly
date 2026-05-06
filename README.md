# Implementation Master Index

## What this is

Five Claude Code instruction files that take two existing codebases and compose them into a regulated industry AI automation platform with an open-source framework layer.

Each file is a direct instruction set for Claude Code — not documentation, not a design doc. Claude Code reads it, goes into the actual filesystem, and does the work described.

---

## Folder structure assumed

```
/                           ← monorepo root (open this in Claude Code)
  /codebase-a/              ← architecture.md system (TypeScript / Node.js)
  /codebase-b/              ← aBOS PE Engine (Python / Temporal)
  /shared/                  ← created by Phase 0 (does not exist yet)
  /platform/                ← created by Phase 2 (does not exist yet)
  /packages/                ← created by Phase 3 (does not exist yet)
```

---

## Phase sequence

| File | What Claude Code does | Prerequisite | Output |
|---|---|---|---|
| `PHASE_0_EXTRACTION.md` | Extracts 12 primitives from both codebases into `/shared/` | Nothing | `/shared/` with 12 generalised, dependency-injected primitives |
| `PHASE_1_CORE_INTEGRATION.md` | Wires `/shared/` into both existing codebases via 6 seams | Phase 0 checklist passes | Both codebases consume shared primitives. Race conditions eliminated. LLM clients abstracted. |
| `PHASE_2_REGULATED_PLATFORM.md` | Builds the shippable product in `/platform/` | Phase 1 checklist passes | Multi-tenant regulated platform. First vertical: PE acquisition. |
| `PHASE_3_OPEN_FRAMEWORK.md` | Packages `/shared/` as `@agentic-core/engine` (npm) + `agentic-core` (PyPI) | Phase 2 stable in production 30 days | Public open-source framework published |
| `PHASE_4_SCALE.md` | Adds distributed transaction guarantees, semantic tool retrieval, workflow versioning, thought retention, and a second vertical (insurance claims) | Phase 2 with 3+ active tenants | Production-hardened platform, two verticals, framework with external users |

---

## How to run each phase with Claude Code

Open the monorepo root in Claude Code. Then for each phase:

```
Read [PHASE_N_NAME.md] completely. 
Do not write any code until you have read the entire file.
Complete every task in the order listed.
Run the validation checklist at the end before stopping.
Do not proceed to the next phase.
```

One phase per Claude Code session. Do not chain phases in the same session — the checklist at the end of each phase is a hard gate.

---

## What you end up with

After all four phases:

- A regulated industry automation platform running in production with paying tenants
- Two workflow verticals (PE acquisition, insurance claims) proving domain-agnosticism
- A public open-source framework used by external developers
- Full production instrumentation: synthetic monitoring, async thought retention, workflow versioning, distributed transaction guarantees
- A clear path to a third vertical and self-serve onboarding without architectural changes

---

## The three decisions to make before starting Phase 0

These cannot be answered by Claude Code. They need a human decision before any code is written:

1. **Product or framework first?** Phase 3 (open framework) assumes Phase 2 (regulated platform) is proven in production first. If you want to lead with the open-source framework, reorder Phase 3 before Phase 2. The technical work is the same — the go-to-market sequence is different.

2. **Single owner of the integration seam.** Phases 1 and 2 require decisions at the `AgentBrain / CampaignWorkflow` boundary. Someone needs to own that seam and be reachable when Claude Code hits an ambiguity.

3. **LLM cost model.** The combined platform runs significantly more LLM inference than either system alone — heartbeats, compaction, cross-examination, policy evaluation, voice qualification. Set a per-tenant cost ceiling before Phase 2 goes live, not after.
