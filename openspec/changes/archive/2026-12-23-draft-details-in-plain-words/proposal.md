## Why

Below the bars, the review of a recording speaks the language of the program: "Quantized from raw pitched events", "Closed high-frequency voice", "113 unplaced (no confident rhythm placement)", which sounds as if hits were lost although every one is written. It lists up to eleven guesses about the key of a few bars, most of them 1 to 27% likely, in the colour of a warning. It calls the accompaniment "a reduction of the separated accompaniment stem" when no stems were separated. And it is long: 10,000 pixels on a phone for a song of 78 bars.

## What Changes

- The parts and their downloads stay in view. Rhythm, chords, key, drums, tablature and ranges move into one closed section, *More about this draft*.
- Its texts are made from the score's data in a musician's words, so older scores read better too.
- A guess about the key is shown only when it is at least as likely as not; other keys from 5% on.
- Notes outside an instrument's range are something to check and stay in view.
- Drum sounds are called "Kick or low drum", "Closed hi-hat or similar" and so on, also in the bar table, while editing and in the MusicXML file.

## Impact

- Specs: `score-review`.
- Code: `app/static/app.js`, `app/static/styles.css`, `app/score_construction.py` (names in MusicXML), `app/main.py` (the saved score gives `rhythmGrids`).
