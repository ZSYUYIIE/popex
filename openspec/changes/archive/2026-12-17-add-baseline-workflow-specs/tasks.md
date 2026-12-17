# Tasks

## 1. OpenSpec in the repository

- [x] 1.1 Initialise OpenSpec with project-scope Claude skills and write `openspec/config.yaml` project context and rules (verify: `openspec list --json` reports the repository root)
- [x] 1.2 Add OpenSpec's MIT notice for the vendored skill files to THIRD_PARTY_NOTICES.md (verify: the notice names OpenSpec 2.4.1, its licence and its source)

## 2. Baseline specs

- [x] 2.1 Write one spec delta per capability listed in the proposal (verify: `openspec validate add-baseline-workflow-specs --strict` passes)
- [x] 2.2 Check every scenario against current behaviour: README implementation status, API list and existing tests (verify: no scenario describes behaviour that main does not have)

## 3. Process

- [x] 3.1 Add the OpenSpec cycle to AGENTS.md: propose, apply, archive within the cycle's pull request, CLI telemetry off (verify: AGENTS.md describes it without changing the Product source of truth)
- [x] 3.2 Run the validation baseline (verify: pytest, compileall and node --check pass, since no application code changed)

## Workflow follow-up

- Archive this change with `openspec archive add-baseline-workflow-specs` in the same pull request, so `openspec/specs/` holds the baseline.
