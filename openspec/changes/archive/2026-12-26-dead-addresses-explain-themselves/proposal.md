## Why

A musician who opens a bookmarked score after deleting its recording sees `{"detail":"Job not found"}` on a white page, with no way back. Any mistyped address does the same.

## What Changes

- A person who opens an address with nothing behind it gets a page in the look of PopEx that says so, says why that can be, and leads to the recordings.
- Programs and the API keep their answers. The status stays 404.

## Impact

- Specs: `recording-intake`
- Code: `app/main.py`, `app/templates/not-found.html`, `app/static/score-notation.css`
