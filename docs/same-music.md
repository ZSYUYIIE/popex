# The same music comes again

A chorus that comes three times is heard three times, and nearly always with the same mistakes. After you correct the chords of a bar, PopEx says where the same music comes again and still has the old chords. You find the offer right under the place where you made the correction, on the piano roll or in the table.

- **Play** each bar to hear whether it is the same there.
- Untick the bars that should stay as they are.
- **Write … there too** changes the others. **Leave them** closes the offer.

Nothing changes unless you press the button. One **Undo** takes back all the bars that were written with one press. The offer goes away with your next correction.

## Which bars are offered

A bar is offered when

- it shows the same chords as the corrected bar did before;
- it is as long, and sounds alike by 0.8 of 1 or more;
- four bars in a row around it are as alike to those around the corrected bar;
- you have not corrected it or said that its chord is right.

How alike two bars are is told by the pitches of the tune, of the bass and of all notes together, without octaves, as when [versions of a song](song-library.md) are matched. At most 100 bars are offered, the most alike ones. Method version: `same-music-v1`, in `app/same_music.py`.

## How often it is right

Measured with 269 drafts of whole pop songs (POP909, MIT, played with sampled instruments), of which some are the same song played differently. 9,871 of their bars have other chords than the published ones, counting also a change on another beat.

| | |
| --- | --- |
| Bars with wrong chords that have an offer | 62% |
| Bars in an offer, in the middle | 2 |
| Offered bars where the published chords are the same as in the corrected bar | 82% |

So about one in five offered bars should stay as it is or needs yet another chord. In songs that repeat a few chords all the time it is more: in a tenth of the songs only half of the offered bars are right. That is why each bar can be played and unticked.

Bars that sound alike but show other chords are not offered. The same correction would be right in one of three.

## What is saved

Each bar gets its own correction in the log, so it stays with its bar when the score is drafted again. Corrections made with one press share a `step`, and undo and redo take the whole step. The prediction is kept, as always.

## Limits

- Only chords are offered. Notes and drum hits are corrected one by one.
- A repeat in another key is not found.
- A repeat with other instruments may sound too different to be found.
