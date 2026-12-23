## Why

The bars of a score follow the recording, also where a player slows down or a musician tapped every beat. The MIDI file does not: it has one tempo for the whole song. Beside the recording in a DAW the two drift apart, and a freely played piece comes back stiff. On 12 tapped piano pieces the worst bar line is 1.9 seconds off (median), and 8 seconds in one of them.

## What Changes

- The MIDI file changes its tempo at bar lines, so that every bar lasts as long as in the recording. A recording with one steady tempo keeps one tempo.
- The recording card says how far into the MIDI file the recording starts, for lining the two up in a DAW.

## Impact

- Specs: `score-export`.
- Code: `app/score_construction.py`, `app/short_bars.py` (`bar_times`, moved from `app/score_audio.py`), `app/main.py`, `app/static/app.js`.
- API: the saved score gains `midiRecordingStartSeconds`. MIDI downloads of existing scores change as well; nothing has to be drafted again.
