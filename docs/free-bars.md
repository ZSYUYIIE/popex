# Bars without drums

A pianist slows down before a cadence and hurries afterwards. A beat tracker that follows the music loses a beat there or counts one twice, and every bar line counted from it is off from then on. In music without drums, PopEx therefore looks for the start of every bar anew (`app/bar_path.py`, model `bar-starts-v1`). Until `beat-grid-v9` it chose one place in the bar for the whole recording.

## How it works

1. **Clues at every pulse.** How far the harmony moves over one, two and four pulses, whether a low note starts and how long it lasts, how long the highest note lasts, and how much is struck (`app/metre_from_notes.py`). A pulse is one beat of the tracker, which may be an eighth note.
2. **A chance for every pulse.** Small decision trees compare each clue with the pulses before and after it and say how likely a bar starts there.
3. **One path.** The bars are the likeliest chain of starts, all two, three, four, six or eight pulses long. Now and then a bar may be a pulse shorter or longer, at a price: that is where the tracker slipped. When the beats lie in one even row, no beat was lost, and no bar slips. Bars of about two seconds are preferred to very short or long ones.
4. **On the beat, or between.** A tracker can follow the off-beats of a song from start to end. The same search therefore runs a second time with every pulse half a beat later. The bars move there when they fit the music clearly better, counting the evidence for bar starts and the share of the notes that fall on a pulse. A bar line you set decides this instead.
5. **Beats.** A bar where the tracker slipped is divided evenly into its beats. When the pulses turn out to be [eighths](#quarters-or-eighths), every other one is dropped. Six eighths grouped in threes are written in 6/8.

## Quarters or eighths

A tracker likes about 115 beats a minute, so it counts a ballad at 60 as 120. Half a bar nearly always starts something as well, a chord or a low note, and so the path above prefers bars of half the length. Since Cycle 251 a question of its own comes first in music with two or four beats to the bar: are the pulses quarters or eighths? (`app/pulse_level.py`)

The song is laid over one bar of four quarters for each of twelve ways to count it, four pulses to the bar or eight, from any of them. Small decision trees judge what falls on every sixteenth of that bar, the low notes by themselves, how far the harmony moves on each beat, how much bars seem to start there and how long the bar lasts.

"Quarters at 120" and "eighths at 60" can sound alike. In doubt the tracked tempo stays: a way with eighths has to be 1.35 times as likely as any without. Fast pulses with next to nothing between them do not need that lead, as before. Pulses slower than 96 a minute are never eighths, and chords that are only held change nothing.

A song counted in eighths is written in 4/4. Little in the notes tells a song in 2/4 from half a bar of 4/4; choose 2/4 under *Time signature* if you count two.

`app/models/pulse-level-v2.json` (149 KB) is made by `scripts/train_pulse_level.py` from 3,055 passages of POP909 (MIT), 1,219 of the OpenScore Lieder Corpus (CC0), and [709 songs as PopEx hears them](#learning-from-what-is-heard). Half of the pop passages have plain made-up chords in place of the piano, struck, strummed or broken, some without a tune. POP909 is full of ballads, so every passage counts by how common its tempo is taken to be. Without that and the lead above, songs at 130 to 170 were right only 58% of the time among training songs held back; with both it is 92%. The songs PopEx is tested on are left out.

| | Before | Cycle 251 |
| --- | --- | --- |
| 40 pop songs without drums, from audio: tempo right | 21 songs | 33 songs |
| The same: bar lines right | 69% | 83% |
| 359 art songs in 4/4, notes only, read in eighths: beat right | 39% | 74% |
| The same songs read in quarters | 86% | 87% |
| 204 art songs in 2/4 read in eighths | 20% | 38% |
| 240 art songs in 3/4 read in quarters, and in eighths | 83% and 92% | 85% and 94% |

Every art song was judged by trees that had not seen it. The seven pop songs that were still wrong were ballads at 54 to 70, counted twice as fast. Of 17 pop songs at 118 and more, all came out as before.

The beats that POP909 publishes do not fit the notes of 41 of its 909 songs, most of them among the fast ones, and some of these were in the training. Trees trained without them, and with songs played up to a fifth faster or slower, do neither better nor worse on songs held back, so the model stayed as it is.

### Learning from what is heard

Until Cycle 259 the trees knew only written songs, whose notes a script had lost, added and moved. What PopEx hears of a voice or of a finished recording is different: of 40 songs without drums, 33 had the right tempo when instruments played them, 26 when a voice sang the tune, and 16 when the recording was finished as in a studio.

So the training script now also plays a minute of a song without drums and has PopEx draft it. It does so in four ways: with or without a made-up singer, and with or without the finish of a studio. Each song is heard in one of them, and those under 60 and from 108 beats a minute, which are rarer, in all four. That gives 709 recordings. Each teaches its beats as they were tracked, and its true quarters and eighths.

| Songs held back from the training, as PopEx heard and tracked them | Before | Cycle 260 |
| --- | --- | --- |
| Below 60 | 5% | 68% |
| 60 to 70 | 42% | 89% |
| 70 to 80 | 79% | 99% |
| 80 to 115 | 99% | 99% |
| 115 and more | 100% | 92% |

The last line is the price: a few songs at 115 and more are now written half as fast. Of the 40 songs that PopEx is tested on, none lost a tempo that was right, and none of eleven faster ones either. [The 40 songs in numbers](what-to-expect.md)

### When it is not sure

Since Cycle 253 the draft says so where the tracked tempo stays but may be twice what you count: a review note names both, and the *Tempo* line under *How the song is counted* reads "Or perhaps 58". One press on *Half as fast* and drafting again changes it. The score document carries the slower tempo as `timing.slowerTempoBpm` (schema 28), or `null`.

It is said when the likeliest way with eighths has at least 0.22 times the chance of the likeliest without. On songs held back from the training that is right in 49% of the heard songs and 60% of the art songs, and it reaches 78% and 72% of those written twice as fast.

### Two beats or four

Half a bar of a slow song is about as long as a usual bar, so the path above often wrote slow songs in four with two beats to the bar. Since Cycle 254 the same trees decide this for songs of 48 to 96 beats a minute. The song is laid out in the eighths of its beats, where a bar of two beats is a bar of four pulses and a bar of four is one of eight. Two are written only when four have less than 0.22 times their chance.

Beats per bar right, notes only, the true tempo set, every song judged by trees that had not seen it:

| | Before | Cycle 254 |
| --- | --- | --- |
| Pop songs in four at 40 to 70 | 71% | 96% |
| The same with plain chords | 86% | 99% |
| Art songs in 4/4 at 40 to 70 | 86% | 97% |
| Art songs in 2/4 at 40 to 70 | 54% | 33% |
| All of these in four at 70 to 96 | 89 to 95% | 99 to 100% |
| Art songs in 2/4 at 70 to 96 | 31% | 10% |

The price is paid by songs in 2/4: most of them are now written in 4/4, with two of their bars in one. The review note says how to change that. From audio, 6 of 51 pop songs in four came out in two once their true tempo was set; now none does.

## What you decide comes first

- A time signature you choose keeps its beats per bar.
- A tempo you set is never halved. Your counted beats still get their bar lines from the notes.
- A bar line you set is kept, and all bars move with it by the same beats. They keep their length, and a bar where the tracker lost a beat stays where it is. Until `beat-grid-v12` the search went back to its own choice after a bar or two in 192 of 237 such moves (99 art songs); now it never does.
- A recording with at least eight drum hits is not touched by any of this.

## What the score says

The score names the notes as the source of its bars (`meterSource: notes`), asks you to check them, and says in how many bars the beat was lost or counted twice (`slippedBars`) and whether the beat was moved off the off-beats (`offBeat`). The bar start is called confirmed only when the chance of these bar lines is at least 75%. On a third of the songs, kept out of the training, such bar lines were right 94% of the time when the bars had the right length. The length is the harder question: without a tempo to go by it was right for 58% of these passages, and most others got bars half or twice as long, so the score always asks you to check it.

## The model

`app/models/bar-starts-v1.json` holds the trees as plain numbers (129 KB). `scripts/train_bar_starts.py` makes it from 2,020 passages of the OpenScore Lieder Corpus (CC0). The notes are loosened, thinned and given false overtones the way a transcription is, and in half of the passages the pulse slips as a tracker's does. The ten songs PopEx is tested on are left out.

## Accuracy

Drafted bar lines that are right, and printed bar lines that are found, in percent (within 0.1 seconds of the published sheet):

| Music | `beat-grid-v9` | `beat-grid-v10` | `beat-grid-v11` |
| --- | --- | --- | --- |
| 12 piano pieces, played freely | 35 and 38 | 49 and 58 | 49 and 58 |
| 10 art songs, voice and piano, steady tempo | 77 and 63 | 78 and 75 | 82 and 82 |
| 14 popular standards with drums | 100 and 98 | 100 and 98 | 100 and 98 |
| 99 more art songs, played with a swaying tempo | | 66 and 71 | 69 and 74 |

The last row was measured with a model trained on other songs only. The tracker followed the off-beats in 8 of those 99 songs; four of them, and Schubert's *Ave Maria*, are now moved onto the beat, and no song that was right is moved.

The gain on the piano is where the player keeps a pulse and bends it: Schubert's *Moment musical* no. 3 goes from 41 to 76, a Mozart sonata movement from 68 to 91, and the *Turkish March* from 77 to 97.

## Limits

- About half of the bar lines in freely played piano music are still wrong. Where the tracker loses the pulse itself, as in Chopin or Brahms, no choice of bar starts helps.
- When harmony and long notes fall on beat 2 throughout, as in Schubert's *Heidenröslein*, the bars start there. The score says that the bar start is unconfirmed, and **Bar lines** moves them.
- 6/8 with a strong second half looks like bars of 3/4 half as long; the review notes say so when the beat is fast.
- Bars of five are not looked for. When you choose 5/4, they are followed the same way.
