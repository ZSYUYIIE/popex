## Why

A beat tracker follows what is loud and even. That can be hi-hats that play between the beats, and then the whole score stands half a beat off: every bar line, every chord change, every tie. One of ten real recordings with drums is written so. Its chords change in the middle of a beat in every bar. PopEx could not find that, because only tracked beats were ever tried as beats.

## What Changes

- In 4/4 with drums, the moments halfway between the tracked beats are tried as beats too. The score stands on them when the drums, bass and chords fit clearly better there.
- A review note says that this happened and how to set it right.
- Tapped beats stay, and a bar line the musician set on a tracked beat keeps the tracked beats.

## Impact

- Specs: score-drafting
- Code: `app/groove_bars.py`, `app/score_api.py`, `app/beat_grid.py` (`beat-grid-v23`)
