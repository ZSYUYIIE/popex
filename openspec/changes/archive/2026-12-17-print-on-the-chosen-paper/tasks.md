# Tasks

## 1. Print layout

- [x] 1.1 Set the page size from the chosen paper when printing (verify: unit test that the page-size style says A4 or letter after printing)
- [x] 1.2 Limit each paper's page height to its printable area, leaving room for the title on page 1 (verify: browser print of a 13-bar score to Letter and A4 PDFs gives 2 pages each, with music on page 1)

## 2. Verification

- [x] 2.1 Run pytest, compileall and node --check (verify: all pass)

## Workflow follow-up

- Archive with `openspec archive print-on-the-chosen-paper --yes` before the pull request is marked ready.
