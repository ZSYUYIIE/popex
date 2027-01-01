# Drum timing corrections

## Write drums where none were heard

A drummer far behind the band can be missed, and the score then has no drum
part. The piano roll still has an empty drum lane under the notes. Press it
where a drum belongs, choose the drum and press **Add hit**. The upper row
proposes a hi-hat, the middle one a snare and the lower one a kick.

With the keyboard, press **D** on the piano roll for a first hit, move it with
the arrow keys and press Enter. **N** proposes the same drum half a beat later,
so Enter and **N** in turn write a steady row.

The hits make a drum part in the notation, MIDI and MusicXML and are heard with
the written notes. The page says that you wrote it. **Undo** takes back one hit
at a time, and the original score stays without drums. A score saved before
PopEx wrote drum notation has to be drafted again first.

## Claps, ride, toms and percussion

PopEx tells seven broad voices apart and never claims more. You can: wherever a
drum is chosen, the list goes on with sounds for what you hear yourself.

| Sound | On the staff | MIDI key |
|---|---|---|
| High tom | top space, normal | 50 |
| Floor tom | second space, normal | 41 |
| Side stick | third space, x | 37 |
| Hi-hat with the foot | below the staff, x, stem down | 44 |
| Ride cymbal | top line, x | 51 |
| Hand clap | fourth line, x | 39 |
| Tambourine | above the staff, triangle | 54 |
| Shaker | above the staff, x | 70 |
| Cowbell | top space, triangle | 56 |

*Cymbal or similar* is written and played as a crash. Percussion has no single
standard for its place on the staff, so say at the rehearsal what a sign means;
notation programs show the name of each sound in the MusicXML.

## Accents and ghost notes

PopEx does not claim how a hit was struck: the strength it measures depends on
the mix. You can say it. Choose a hit on the piano roll and press **Accent** or
**Ghost note**, or the keys **A** and **G**. Press again for a plain hit.

An accent gets its sign in the notation, a ghost note gets its notehead in
parentheses, and both are in the MusicXML. In the MIDI file and the written
notes an accent is louder than every plain hit and a ghost note much softer.
Hits struck at the same time by the hands share one accent sign.

Copying a groove takes the strokes along: mark them in one bar, then copy it.

## Fills in triplets

PopEx writes the drums it hears on eighths or sixteenths. A fill in triplets
can be written by you. Choose **Eighth triplets** or **Sixteenth triplets**
under **Steps**, or press **T**: *Earlier*, *Later* and the arrow keys then move
a hit by a third or a sixth of a beat, a press in the drum lane finds the
nearest third, and **N** proposes the next hit of the triplet. In the table,
type 1.33 and 1.67 for the thirds of beat 1.

The notation puts a bracket with a 3 or a 6 over the beat, or one bracket over
two beats for a quarter-note triplet. Hands and foot are bracketed on their own.
Beats of 6/8 and 12/8 already divide in three, so those scores take no triplets.
Scores saved before schema 19 have to be drafted again first.

## Copy a groove to other bars

Write or mend the drums of one bar, choose one of its hits and open **Copy the
drums of bar 1 to other bars**. Choose whether one, two or four bars are
copied, name the first and the last bar that get them, and press **Copy the
drums**. Longer patterns repeat in their order: two bars copied from bar 1 to
bars 3 to 7 put the drums of bar 1 in bars 3, 5 and 7.

The named bars then hold these drums and no others. A hit that was already
right stays as PopEx heard it, and only the missing ones are marked as added by
you. A shorter bar takes the part that fits. One **Undo** brings back what all
the bars held before. Copy the groove first, then write the fills.

The correction for each bar is stored on its own, as one step:

```json
{"op":"set_bar_drums","target":{"measureIndex":1},"hits":[{"beat":0,"broadVoice":"low_drum"},{"beat":1,"broadVoice":"mid_drum"}]}
```

## Change matching hits

If an open hi-hat is written as a cymbal throughout a groove, choose one
of those hits on the piano roll. With the roll focused, press **D** and
use the arrow keys to reach a hit. Open **Change matching hits** to see
other displayed bars with the same written drum at the same beat.
Only the chosen hit starts checked.

Use **Play bar** to listen with the current playback source. Check each
bar you want to change, choose **Open hi-hat or similar** under **Change
to**, then press **Change selected hits**. One **Undo** restores the whole
selection. The original score stays available.

The list uses the current score, so a short bar can only match beats it
contains. Hidden hits and other pages are left out. Matching positions
can sound different. Listen before selecting another bar.

## Move an individual hit

Under *Edit in a table*, each listed drum hit has a Timing disclosure with Bar and Beat
fields and an explicit Save drum timing button. Bar and Beat count from 1 in
the interface. Beats are quarter-note beats; drum placement uses quarter-beat
(sixteenth-note) steps, also when the draft wrote the drums on eighths, or the
[steps of triplets](#fills-in-triplets). Scores saved before schema 19 place
drums on eighths only and take half-beat steps.

In a bar with two beats, **Add hit** offers positions up to 2.75 (2.5 on
older scores). When you move a hit, changing **Bar** updates the limit for
**Beat**. If you entered 3 and then picked a two-beat bar, the field keeps
3 and asks you to correct it when you save. No hit moves until you choose
a valid position. The same rule applies to the start of a note. Notes can
still last into the next bar.

The existing correction endpoint accepts this strict operation inside a request
with the current `expectedRevision`:

```json
{"op":"set_hit_timing","target":{"eventId":"d_crash_2","hitIndex":0},"measureIndex":0,"beat":3.5}
```

JSON bar index and local beat are zero-based. The bar must exist and the local
beat must be less than the length of that bar. Invalid steps, extra fields,
booleans, strings, non-finite numbers and out-of-range values are rejected.
No bar is silently added. The operation uses the existing schema-1 correction
log without a database or saved-score migration. Existing logs remain readable;
older apps cannot interpret this operation and must not rewrite the log after
a downgrade.

Only notation placement changes. Raw seconds/beats, source identity, raw kind,
strength, confidence, interpretation placement and original quantization-shift
evidence remain unchanged. Original warnings and off-grid/unplaced counts refer
to that prediction evidence, not the size of a musician's subsequent edit.
The additive `corrections.review.hitTiming` map records original absolute
quantized beats under `eventId#hitIndex`. Existing `review.hits` values remain
original voice strings. The UI marks changed timing in normal and editing views.

Every colliding hit remains in the score. Two hits of the same voice in one slot
produce one notated hit and collapsed evidence; moving one away can restore it
to notation. Deterministic selection prefers edited hits, then confidence and
the original grid-shift evidence. Different voices can still sound together.
Corrected MusicXML and MIDI use the edited slot; original exports remain
available. Undo, redo and reset use the existing revision-checked workflow.

Rebuilds replay on the same sounded hit (its kind and time), also when a new
transcription numbers the events differently. If a target or requested bar
disappears the correction is reported as not applicable, never dropped or
redirected. Edits are bar-relative, not absolute seconds; review alignment if a
future automatic tempo/meter/grid-origin rebuild changes the bar grid.

This change does not rerun inference, change the drum grid, add notation
engraving or merge parts from different recordings.

## When the song is counted again

Drums that you wrote, moved or copied [stay with their moment in the recording](note-timing-corrections.md) when the bar lines, the tempo or the time signature change.
