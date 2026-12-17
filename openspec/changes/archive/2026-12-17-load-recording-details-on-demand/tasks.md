# Tasks

## 1. On-demand loading

- [x] 1.1 Track opened recordings, and load a recording's step details when its review section opens or a step is running (verify: frontend test that a collapsed recording fetches no interpretation, harmony or full score, and that opening it does)
- [x] 1.2 Fetch the light score detail for collapsed cards and one full score for the hero roll; fetch the full score when a recording is opened (verify: frontend test of the URLs requested)
- [x] 1.3 Keep refreshes, corrections, edit mode and stale-detail invalidation working on opened recordings (verify: existing frontend suites pass, updated where they expected eager loading)

## 2. Verification

- [x] 2.1 Run pytest, compileall and node --check (verify: all pass)
- [x] 2.2 Profile the page with the same four recordings on main and on the branch, and run both browser walkthroughs (verify: bytes and time drop; walkthroughs pass with no page errors)
- [x] 2.3 Update README (status) (verify: the recording-card bullet says details load when opened)

## Workflow follow-up

- Archive with `openspec archive load-recording-details-on-demand --yes` before the pull request is marked ready.
