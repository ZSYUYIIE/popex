# A dense recording of half an hour gets its score

## Why

A dense recording of 29 minutes ends without a score (issue #930). The printed score has 7.9 million characters and 6 million were allowed, although PopEx keeps up to 16,000 notes and the notation page reads 24 MB.

## What Changes

- A printed score may have 20 million characters. The limit is kept with the other limits.

## Impact

- Spec: score-export
- Code: `app/score_limits.py`, `app/score_construction.py`
