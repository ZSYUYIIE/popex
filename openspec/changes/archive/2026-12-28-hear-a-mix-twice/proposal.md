## Why

The melody and the accompaniment are the weakest measured parts of a full mix. A snare or a cymbal covers the moment at which a note begins, so the note model hears the note but not its start. The note is then joined to the one before, starts late, or is taken for an echo.

Where the 6,475 melody notes of 40 songs with real drummers are in today's drafts:

| | |
| --- | --- |
| written in the melody | 61.6% |
| written in the accompaniment | 13.8% |
| the pitch sounds, but starts at another moment | 18.3% |
| nothing at that pitch | 6.5% |

So few notes are not heard at all. In six songs the start of a melody note stood out from chance in 75% of the cases, and in 82% after everything short and noisy was taken out of the recording (median filtering of the spectrum). How clearly the note itself sounds stays the same.

## What Changes

- A full mix goes through the note model twice: as it is, and after everything short and noisy (a column in the spectrum rather than a line) was taken out by median filtering.
- The two views are averaged. For the start of a note the surer view counts half, because a drum can only hide a start from one of them.
- The trees that judge the notes of a mix (played notes, tune, bass, bass strikes) are learned again on what is heard now. Those for repeated notes of the tune and for the lowest notes of a bass stay as they are; all numbers are measured with them, and learning them again is left for later.
- Stems, voices alone and instruments alone are heard as before.

## Capabilities

### Modified Capabilities

- `transcription`: notes that begin under a drum are heard.

## Impact

`app/second_view.py` (new), `app/note_model.py`, four model files in `app/models/`, the versions of the transcription and of the trees, tests, docs, `THIRD_PARTY_NOTICES.md` (new file names, same sources). No new dependency. A full mix takes a second pass through the note model. Existing notes stay; a new draft hears a song anew.
