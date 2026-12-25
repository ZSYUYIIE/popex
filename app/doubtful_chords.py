"""Which chord symbols of a score may well be wrong, and what they could be instead.

:mod:`app.audio_chords` says how sure each chord is as it is named and keeps the next likely ones. In 60 pop and
practice songs from a full mix 7% of the chords are wrong. Of those that are less sure than ``DOUBT_BELOW``,
one in ten, 43% are wrong, and they hold 62% of all wrong ones. The right chord is then among the three kept
with it four times in five. See docs/audio-chords.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

DOUBT_BELOW = 0.75


def _plain(symbol: str) -> str:
    """The chord without the bass after its slash, which the bass line adds later."""
    return symbol.partition("/")[0]


def doubtful_chords(measure: Mapping[str, Any], bar_beats: float) -> list[dict[str, Any]]:
    """``{"beat", "others"}`` for each chord of a bar that is not sure, from the harmony the score keeps beside it."""
    whole = measure.get("chordSymbol")
    chords = [{"beat": 0.0, "symbol": whole}] if whole is not None else list(measure.get("chordChanges") or ())
    found = []
    for index, chord in enumerate(chords):
        start = float(chord["beat"])
        end = float(chords[index + 1]["beat"]) if index + 1 < len(chords) else float(bar_beats)
        heard = [
            (min(end, entry["endBeat"]) - max(start, entry["startBeat"]), entry)
            for entry in measure.get("harmony") or ()
            if not entry["unresolved"] and _plain(entry["symbol"]) == _plain(chord["symbol"])
        ]
        heard = [(shared, entry) for shared, entry in heard if shared > 0]
        if not heard or "others" not in heard[0][1]:
            continue
        entry = max(heard, key=lambda item: item[0])[1]
        if entry["others"] and entry["confidence"] < DOUBT_BELOW:
            found.append({"beat": start, "others": list(entry["others"])})
    return found
