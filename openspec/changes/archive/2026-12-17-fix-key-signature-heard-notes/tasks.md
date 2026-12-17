# Tasks

## 1. Tonal context

- [x] 1.1 Treat two same-tonic readings as indistinguishable only when neither side's own pitch classes are heard above the noise of the pitch classes outside both (verify: unit tests for "F heard, F# silent" and "neither heard")
- [x] 1.2 Bump `modal-collections` to v4 and `score-pipeline` to v23, with stale reason `key-signature-notes` for older scores with notes (verify: stale-reason test and pins)

## 2. Musician-facing text and docs

- [x] 2.1 Add the stale explanation to the review warnings and the recording page (verify: frontend test)
- [x] 2.2 Update README implementation status (verify: text names v4 and the rule)

## 3. Verification

- [x] 3.1 Run pytest, compileall and node --check (verify: all pass)
- [x] 3.2 Draft the browser-journey C-major song again on main and on the branch (verify: main writes one sharp, the branch writes no sharps)

## Workflow follow-up

- Archive with `openspec archive fix-key-signature-heard-notes --yes` before the pull request is marked ready.
