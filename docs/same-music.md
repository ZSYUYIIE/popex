# The same music comes again

A chorus that comes three times is heard three times, and nearly always with the same mistakes. So a correction can be made in all of them at once.

## Chords

After you correct the chords of a bar, PopEx says where the same music comes again and still has the old chords. You find the offer right under the place where you made the correction, on the piano roll or in the table.

- **Play** each bar to hear whether it is the same there.
- Untick the bars that should stay as they are.
- **Write … there too** changes the others. **Leave them** closes the offer.

Nothing changes unless you press the button. One **Undo** takes back all the bars that were written with one press. The offer goes away with your next correction.

## Notes

Choose a note on the piano roll. If it comes again where the same music is played, the panel says in which bars: **Do the same in bars 18 and 42**. Tick the box, or press **R**, and those notes get an outline. From then on whatever you do with the chosen note is done with them too: it is right, delete, higher, longer, another line, another string. The box stays ticked for the notes that follow, until you untick it or load the page again. One **Undo** takes back everything that was done with one press.

It is the same note when it has the same pitch, line and place in the bar. Some are left out:

- A note you have called right is only changed by itself.
- A doubtful note takes only doubtful ones along. PopEx was sure of the others for a reason.
- A note you have changed goes on together with those that were changed with it.

## Which bars are offered

Two bars have the same music when they are as long, sound alike by 0.8 of 1 or more, and four bars in a row around them are as alike. For a note, at most 32 such bars are named, the most alike ones. For a chord, a bar is offered when

- it shows the same chords as the corrected bar did before;
- you have not corrected it or said that its chord is right.

How alike two bars are is told by the pitches of the tune, of the bass and of all notes together, without octaves, as when [versions of a song](song-library.md) are matched. At most 100 bars are offered, the most alike ones. Method version: `same-music-v1`, in `app/same_music.py`.

## How often it is right

### Chords

Measured with 269 drafts of whole pop songs (POP909, MIT, played with sampled instruments), of which some are the same song played differently. 9,871 of their bars have other chords than the published ones, counting also a change on another beat.

| | |
| --- | --- |
| Bars with wrong chords that have an offer | 62% |
| Bars in an offer, in the middle | 2 |
| Offered bars where the published chords are the same as in the corrected bar | 82% |

So about one in five offered bars should stay as it is or needs yet another chord. In songs that repeat a few chords all the time it is more: in a tenth of the songs only half of the offered bars are right. That is why each bar can be played and unticked.

Bars that sound alike but show other chords are not offered. The same correction would be right in one of three.

### Notes

Measured with drafts of ten whole pop songs (POP909, as above, `stem-notes-onset-v49`) that have their bar lines right. They have 4,834 doubtful notes.

| Of the doubtful repeats of a doubtful note | |
| --- | --- |
| that is right: right too | 95% |
| that nobody played: nobody played them either | 89% |
| that nobody played: right after all | 5% |

A musician who goes through all doubtful notes with the box ticked decides 3,763 times instead of 4,834, 22% fewer.

The repeats PopEx was sure of are another matter: where a doubtful note is wrong, a third of them is right. That is why they stay.

A missing note is not offered to the repeats. It would be right in only 52% to 71% of the cases, by line.

## What is saved

Each bar gets its own correction in the log, so it stays with its bar when the score is drafted again. Corrections made with one press share a `step`, and undo and redo take the whole step. The prediction is kept, as always.

## Limits

- Drum hits are corrected one by one, and a missing note is added in one bar at a time.
- A repeat in another key is not found.
- A repeat with other instruments may sound too different to be found.
