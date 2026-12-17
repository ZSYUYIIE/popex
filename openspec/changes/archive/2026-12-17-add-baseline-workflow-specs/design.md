# Design

## Context

PopEx's canonical product definition is the README's Product source of truth. AGENTS.md defines the cycle workflow: one GitHub issue and one pull request per cycle, with a validated handoff block. OpenSpec is added on top of that workflow, not in place of it.

## Goals / Non-Goals

**Goals:**
- One behaviour contract per step of the defining workflow, checkable with `openspec validate --strict`.
- Each later cycle is decided and recorded as an OpenSpec change inside its own pull request.

**Non-Goals:**
- Restating implementation details, file names or versions in specs (README status and docs keep those).
- Replacing the Product source of truth, the handoff block or CI.

## Decisions

- **Baseline through a change, not hand-written specs.** The baseline is proposed as change `add-baseline-workflow-specs` and archived with `openspec archive`, so `openspec/specs/` is produced by the tool the same way later changes will update it. Alternative: write `openspec/specs/` directly, which skips the validation of the delta format.
- **Capabilities follow the defining workflow.** One capability per workflow step keeps each spec small and makes a gap in the workflow show up as a missing or failing requirement. Alternatives were one spec per module (which mirrors code, not behaviour) and a single workflow spec (too broad to amend safely).
- **Skills vendored per project.** `openspec init --scope project` writes the skills to `.agents/skills/` with links from `.claude/skills/`, so every agent session on the repository has the same workflow without a global install. Their MIT notice is added to THIRD_PARTY_NOTICES.md.
- **CLI is a contributor tool.** It is not added to `pyproject.toml` or the Docker image. Contributors run it with telemetry off (`OPENSPEC_TELEMETRY=0`), since PopEx keeps work private.
- **Apply follows propose without a pause.** The musician's standing goal authorises continuous cycles, so a change is applied once its artifacts validate. Each pull request states this.

## Risks / Trade-offs

- [Specs drift from behaviour] → Every cycle that changes behaviour must carry a spec delta, and archive updates the specs in the same pull request.
- [Symlinked skill folders on Windows checkouts] → The links only matter to agents; the application never reads them.
