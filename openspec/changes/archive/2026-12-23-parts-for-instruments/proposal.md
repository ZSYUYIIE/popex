## Why

A score comes only at the pitch it sounds. A clarinet, trumpet, saxophone or horn player reads another key than the piano, so the melody PopEx writes for them has to be copied out by hand or moved in another program. That is the time the product exists to save. The octave is a second obstacle: a line sung by a low voice lies outside what a trumpet plays.

## What Changes

- On the notation page a line of one voice can be written for eleven instruments, among them clarinet, trumpet, four saxophones and horn. Key signature, notes, accidentals and chord symbols move together.
- The line moves by whole octaves when most of it would otherwise lie outside the instrument's comfortable range, and the page says so.
- What is shown is what is printed and downloaded. The choice of instrument is remembered in the browser.
- The saved score does not change.

## Impact

- Specs: `score-export`.
- Code: new `app/written_for.py`; `app/score_construction.py`, `app/score_pipeline.py`, `app/spelling.py`, `app/main.py`, the notation page.
- API: MusicXML downloads of a part take `instrument`; the saved score lists `instruments`, and each part says whether it can be written for one.
