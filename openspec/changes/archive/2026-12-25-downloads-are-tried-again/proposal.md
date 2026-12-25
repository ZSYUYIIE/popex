## Why

On the pull request of Cycle 207 the check of the MusicXML schema failed because one of three files could not be downloaded at that moment. No test had run, and the whole CI run had to be started again by hand.

## What Changes

- The download is tried up to five more times, and says what went wrong if it still fails. The files are still checked against their SHA-256.

## Impact

- Affected specs: none
- Affected code: `.github/workflows/ci.yml`
