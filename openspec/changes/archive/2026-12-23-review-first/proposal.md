## Why

The review is buried under technical detail (issue #317). For a 31-second song, opening "Review, correct and see each step" makes the page 33,700 pixels tall. The bars, the corrections, the tempo and the time signature come after five sections about the analysis, and one of those, a list of harmony windows that is open by default, takes 22,000 pixels. Internal names such as `mix_melody` are shown, and the same warnings appear twice. Four large files are downloaded that most musicians never look at.

## What Changes

- **Review and correct** starts with the score: piano roll, review notes, how the song is counted, corrections, bars, tablature, stems.
- **How this draft was made** is a second section below it, closed until asked for. Analysis, notes, parts and chords load only when it is opened, or while one of its steps runs.
- Tempo, time signature and bar lines form one group above the bars, with **Draft again** beside them when they make the score out of date.
- Review notes that say what the musician can do come first; three are shown and the others are one click away.
- Warnings name the melody, bass line and chords instead of internal line names, and are not repeated.

## Impact

`app/static/app.js`, `app/static/styles.css`, tests, `README.md`, `docs/one-action-draft.md`. Capability: `score-review`. No API or saved data changes.
