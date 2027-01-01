"""How much music one recording may hold, from the detectors to the printed score.

The limits only keep a damaged or hostile file from filling the memory. They
have to leave room for half an hour of a dense song: about 1000 notes and 600
drum hits a minute at the most, 500 and 250 as a rule.
"""

from __future__ import annotations

# The notes PopEx writes down: in one line, and in all lines together.
MAX_LINE_NOTES = 12_000
MAX_HEARD_NOTES = 16_000
# A score has room for the notes a musician adds.
MAX_SCORE_NOTES = 20_000
# Moments at which drums are struck, and the drums struck there.
MAX_DRUM_EVENTS = 12_288
MAX_DRUM_HITS = 3 * MAX_DRUM_EVENTS
# The characters of a printed score. 29 dense minutes took 7.9 million. The notation page reads up to 24 MB.
MAX_MUSICXML_CHARACTERS = 20_000_000
