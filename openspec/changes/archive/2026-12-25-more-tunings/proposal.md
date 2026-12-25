## Why

Slide and folk guitarists play in Open D and Open E, and much rock is played in Drop C, with the bass a whole step down. PopEx offered none of these, so their tablature showed frets that nobody in that tuning plays.

## What Changes

- Guitar: Open D (D A D F# A D), Open E (E B E G# B E) and Drop C (C G C F A D). Bass: whole step down (D G C F).
- The review page lists the same tunings as the server, and a test keeps the two lists alike.

## Non-goals

- Detecting the tuning, more strings, or tunings outside a fixed list.

## Impact

- `app/tablature.py`, the tuning menus in `app/static/app.js`. Saved requests and scores in other tunings are unchanged.
