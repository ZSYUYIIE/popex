# CI keeps the MusicXML schema

## Why

The check of the exported MusicXML downloads the published schema on every run. Twice the download was refused with status 503 for longer than its retries, the last time on `main` after pull request 713, and the check failed although nothing was wrong with PopEx.

## What changes

- The three schema files are kept in the CI cache under the pinned commit and downloaded only when they are missing.
- Their checksums are still compared on every run, and the files stay out of the repository.
