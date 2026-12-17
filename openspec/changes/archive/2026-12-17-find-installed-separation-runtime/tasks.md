# Tasks

## 1. Detection

- [x] 1.1 Detect a runtime installed in the installers' default folders when `STEM_SEPARATION_ENABLED` is unset, and fill unset worker, lock and profile settings from it (verify: unit tests for Linux and Windows layouts, the missing lock, unsupported computers, explicit false and explicit settings)
- [x] 1.2 Report `stemSeparation` in `/api/health` without affecting its status or exposing paths (verify: API test)

## 2. Page

- [x] 2.1 Show the Separated stems panel with the setup command when separation is off (verify: frontend test for supported, unsupported and enabled cases)
- [x] 2.2 Update README configuration and setup notes (verify: the table and setup sections say the runtime is found automatically)

## 3. Verification

- [x] 3.1 Run pytest, compileall and node --check (verify: all pass)
- [x] 3.2 Start PopEx with a broken runtime in the default folder and with none (verify: drafting still completes from the full mix with a reason; the panel shows in the browser with no page errors)

## Workflow follow-up

- Archive with `openspec archive find-installed-separation-runtime --yes` before the pull request is marked ready.
