# Bars without drums

A pianist slows down before a cadence and hurries afterwards. A beat tracker that follows the music loses a beat there or counts one twice, and every bar line counted from it is off from then on. In music without drums, PopEx therefore looks for the start of every bar anew (`app/bar_path.py`, model `bar-starts-v1`). Until `beat-grid-v9` it chose one place in the bar for the whole recording.

## How it works

1. **Clues at every pulse.** How far the harmony moves over one, two and four pulses, whether a low note starts and how long it lasts, how long the highest note lasts, and how much is struck (`app/metre_from_notes.py`). A pulse is one beat of the tracker, which may be an eighth note.
2. **A chance for every pulse.** Small decision trees compare each clue with the pulses before and after it and say how likely a bar starts there.
3. **One path.** The bars are the likeliest chain of starts, all two, three, four, six or eight pulses long. Now and then a bar may be a pulse shorter or longer, at a price: that is where the tracker slipped. When the beats lie in one even row, no beat was lost, and no bar slips. Bars of about two seconds are preferred to very short or long ones.
4. **On the beat, or between.** A tracker can follow the off-beats of a song from start to end. The same search therefore runs a second time with every pulse half a beat later. The bars move there when they fit the music clearly better, counting the evidence for bar starts and the share of the notes that fall on a pulse. A bar line you set decides this instead.
5. **Half bars.** In 4/4 a bar may also have [two beats](#half-a-bar).
6. **Beats.** A bar where the tracker slipped is divided evenly into its beats. When the pulses turn out to be [eighths](#quarters-or-eighths), every other one is dropped. Six eighths [grouped in threes](#three-or-six) are written in 6/8.

## A slip has its price

In classical music the accents often fall against the bar for a while, as on the second beat of a mazurka. Up to `beat-grid-v58` such a stretch was enough to move the bar lines there by a beat and back again a few bars later, although the beat had been followed without a fault. Since `beat-grid-v59` a bar with a beat too many or too few costs more than twice as much (7 instead of 3 in log odds). A beat that is lost for good is still worth it. How sure the bars are is judged at the old price, so doubt about such stretches stays visible.

Measured on 156 passages of a minute from 80 pieces and movements in the corpus of music21 (mostly string quartets by Haydn, Mozart, Beethoven and Schumann, chorales by Bach and piano music), as notes with a fifth of them missing and some false overtones:

| At least 90% of the bar lines right | Before | Now |
| --- | --- | --- |
| Beats that wander a little (2% at random) | 48 | 59 |
| The same, once every bar line is moved by the same number of beats | 52 | 65 |
| Beats that wander more (4%) | 35 | 45 |
| The same, once moved | 41 | 52 |

Twenty-five of the pieces were also played by sampled instruments and drafted from the sound: 53% of the bar lines were right on average and 57% are now, in the mazurka 41 and 99%. In 98 pop songs without their drums it is 79 and 80%, three gain and none loses more than five points. Nobody played these pieces freely. What people play with a free tempo could not be measured this time.

Bars that start on another beat throughout, often half a bar later, are the usual fault that remains. *Bar lines* moves them all at once. The pieces were used for measuring only and are not part of PopEx.

## Quarters or eighths

A tracker likes about 115 beats a minute, so it counts a ballad at 60 as 120. Half a bar nearly always starts something as well, a chord or a low note, and so the path above prefers bars of half the length. Since Cycle 251 a question of its own comes first in music with two or four beats to the bar: are the pulses quarters or eighths? (`app/pulse_level.py`)

The song is laid over one bar of four quarters for each of twelve ways to count it, four pulses to the bar or eight, from any of them. Small decision trees judge what falls on every sixteenth of that bar, the low notes by themselves, how far the harmony moves on each beat, how much bars seem to start there and how long the bar lasts.

"Quarters at 120" and "eighths at 60" can sound alike. In doubt the tracked tempo stays: a way with eighths has to be 1.35 times as likely as any without. Fast pulses with next to nothing between them do not need that lead, as before, nor do [long songs](#long-songs). Pulses slower than 96 a minute are never eighths, and chords that are only held change nothing.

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

### Long songs

The trees learned from passages of about a minute. Laid over one bar as a whole, a song of four minutes goes wrong easily: after half a bar, or where the tracker lost a beat, everything that follows falls on wrong places of that bar. The picture is smeared, and the likelier answer is then the tracked tempo.

So a song of 125 pulses or more is asked in stretches of 96 pulses, each starting half a stretch after the one before. Every stretch says how many times as likely the best way with eighths is as the best without, and the geometric mean decides. A stretch with fewer than 40 notes has no say. [Songs with drums](beat-grid.md#bars-under-a-real-groove) are asked in the same way.

Tempo right, in whole pop songs of about four minutes, drafted from audio:

| Songs | Laid over one bar | Stretch by stretch |
| --- | --- | --- |
| 61 without drums, up to 72 beats a minute | 42 | 53 |
| 23 such songs with a made-up singer | 19 | 20 |
| 79 without drums, 100 beats a minute or more, some of them sung | 76 | 76 |
| 41 readings with drums whose pulses are eighths | 37 | 41 |
| 39 readings with drums whose pulses are beats | 39 | 39 |

Among the first two rows, 13 songs got their tempo back and one lost it. (The bar lines of these songs are not compared here for the fast ones: in about a dozen of them, such as 208, 656 and 874, POP909 puts every bar one beat early. The low piano notes fall on its second beat, and PopEx starts its bars there.) The notes and beats of these songs were kept from drafts and judged by both ways. Some of the songs were in the training of the trees. A recording of 19 minutes takes two seconds more.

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

### Three or six

In slow 6/8 the tracker follows the eighths, and three of them sound like a bar of three. Until `beat-grid-v27` most such songs were written in 3/4 with every bar cut in two. Since Cycle 262 small trees (`app/three_or_six.py`, model `three-or-six-v1`) decide between three things that music in threes can be: 3/4 counted in quarters, 3/4 counted in eighths, and 6/8. They work like those above. The song is laid over one bar for each way to count it, 15 in all, and what falls on every twelfth of the bar, how far the harmony moves on it, how much bars seem to start there and how long the bar lasts go into the trees.

`scripts/train_three_or_six.py` makes them from 2,091 passages of the OpenScore Lieder Corpus (CC0) and from 805 that PopEx heard, played by sampled instruments, some with a made-up singer. The tempo is a strong sign: in 216 scores in 6/8 that name one, the eighths go at 218 a minute in the middle, and in 280 scores in 3/4 the quarters go at 85. So the training takes every metre at the tempos its scores name.

Songs with at least four in five bar lines right, from the notes PopEx heard, every song judged by trees that had not seen it, the songs in eighths taken at usual tempos:

| | Before | Cycle 262 |
| --- | --- | --- |
| 267 songs in 6/8 | 30% | 46% |
| The same, 6/8 chosen by the musician | 14% | 69% |
| 318 songs in 3/4 | 58% | 58% |
| 56 songs in 3/8, now often two bars in one of 6/8 | 52% | 23% |

**When you choose 6/8 or 12/8** (`app/chosen_six_eight.py`), a bar may start on any eighth, so those have to be found. In livelier songs the tracker follows the quarters or the dotted quarters. The notes are therefore followed at one, one and a half, two and three times the tracked tempo, and the trees say where the song sounds most like 6/8. A tempo you typed says how long the eighths are.

**When the dotted quarters were tracked.** Two beats of 6/8 then look like beats of 4/4. Since Cycle 263 the song is followed again in eighths, as if you had chosen 6/8, when more of its notes start on thirds of the beat than on quarters and halves of it, and at least three in a hundred on the first third (`more_on_thirds` in `app/beats_in_threes.py`). The last condition keeps shuffles in 4/4, whose first third is hardly ever played. Of 60 such songs in 6/8, 39 are found, and of all 267 songs in 6/8 above, 54% now have at least four in five bar lines right instead of 46%. Of 675 pop drafts in 4/4, three were taken for 6/8. In two of these the written notes really divide every beat in three, though the collection counts them in four; one was wrong. Of 138 pop songs swung to exact triplets by a program, five were, and of 139 swung a little less, one.

**When the eighths are too fast.** In a presto the dotted quarters go by at 100 to 120 a minute and the eighths at more than 300, which is faster than they can be followed by themselves: only every other one was, and the song was written in 3/4 at two thirds of its speed or less. Since `beat-grid-v60` each followed beat is divided in three there. The first third has to hold at least eight in a hundred notes then, so that a fast shuffle stays in 4/4. In passages of the first movement of Mozart's "Hunt" quartet at 107 dotted quarters a minute, 80 to 99% of the bar lines are right instead of 31 to 40% (notes only, two passages with two different tempi each), and 64 instead of 22% of it drafted from the sound. A presto by Haydn gets its real speed and 6/8, but every bar starts in the middle of the real one, which *Bar lines* has to move.

**When the quarters were tracked.** Three quarters are a bar of 3/4 and of 6/8 alike. Since Cycle 267 the trees are asked about the eighths between them too, together with [the counts](beat-grid.md#two-groups-of-three-in-a-bar) that decided alone before. Of the 267 songs in 6/8 above, 133 now have the right time signature and at least four in five bar lines right, instead of 108. Of the 318 in 3/4 it is 175 instead of 174.

**When it is not sure.** Where the likeliest way in 3/4 and the likeliest in 6/8 are within a factor of two, a review note names the other one and the setting that changes it. A very fast waltz is such a case.

## Half a bar

Many pop songs have one bar of two beats, often just before a chorus. Until Cycle 310 PopEx looked for such bars only [where drums play](beat-grid.md#a-single-shorter-bar), so an acoustic version was half a bar off from there to the end.

Now a bar of 4/4 may have two beats without drums too, at a price. It is written only where the bars after it clearly start two beats sooner. Two things say so:

- **The pulses**, by the same chances as above.
- **Music that comes again** (`app/repeats.py`). For every beat PopEx looks for the place in the song where the four bars around it are most alike, by the highest notes, the lowest and all together. A chorus that is played again has its bar lines at the same places. When half a bar was missed in between, they are elsewhere, and that is heard from far away. Starting from the likeliest path, half bars are put in, moved and left out one by one as long as the pulses and the repeats together gain by it.

No such bar is written within five bars of the start or the end. A found bar is listed under **A shorter bar** and named in a review note. You can move or remove it, and your own list always comes first.

Whole songs from POP909 without drums, played with sampled instruments and drafted from the audio. Bar lines are right within 0.12 seconds, precision and recall combined:

| Songs | Before | Cycle 310 |
| --- | --- | --- |
| 44 with a bar of two beats inside | 67%, one right throughout | 86%, 19 right throughout |
| 24 without | 87%, 18 right throughout | the same |

In 24 of the 44 songs the half bar was made by cutting two beats out of the song. In the others it is in the published bar lines, and the song's own repeats agree with it. Three in five half bars are found, some of them a few bars off, and none was written in a song without one. One song lost a fifth of its right bar lines; two others, nearly all wrong before, lost a little. Where the tempo was read half or twice as fast, none is found. Without the repeats it would be 85% and 18 songs.

Half a bar must not be heard in free playing. Of 76 performances of piano pieces in 4/4 by real pianists, four were given one, and the share of right bar lines stayed at 37%. Of 268 art songs in 4/4, sung for 40 seconds, three were.

The repeats were also tried in songs with drums, on 41 recordings: 30 songs were right throughout instead of 29, and slightly fewer bar lines in all. So nothing changed there.

In Cycle 315 a second look was tried in songs with drums: trees that see how the bar lines hold up to 16 bars before and after each beat, with and without those of the places that sound the same. In 522 songs made from notes with a half bar inside it brought the bar lines from 93 to 95%. In 62 recordings, which are what counts, they fell: from 96 to 95% in 41 of them and from 95 to 91% in the other 21. Offering the musician the likeliest other place for a half bar would not help much either: in 72 recordings, 21 of them not right throughout, the first offer made two clearly better. What is wrong is mostly a half bar found one to three bars beside its place, which **A shorter bar** moves.

## What you decide comes first

- A time signature you choose keeps its beats per bar.
- A tempo you set is never halved. Your counted beats still get their bar lines from the notes.
- A bar line you set is kept, and all bars move with it by the same beats. They keep their length, and a bar where the tracker lost a beat stays where it is. Until `beat-grid-v12` the search went back to its own choice after a bar or two in 192 of 237 such moves (99 art songs); now it never does. Where eighths were followed, as in 6/8, the line may also lie on an eighth between two quarter notes. Until `beat-grid-v60` such a line, which is what moving 6/8 by half a bar gives, put every bar line half an eighth beside the notes: in 16 of 27 such moves in passages of classical scores, now in none. A first beat that lies just before the recording is left out. Until `beat-grid-v61` a moved bar that started on it cost the score all its followed beats, in 16 of 336 moves by whole beats.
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
- One in seven songs in 6/8 whose quarters were tracked is still written in 3/4, and one in three whose dotted quarters were tracked in 4/4. Choosing 6/8 mends most of these. An evenly played shuffle may be written in 6/8; choose 4/4 then.
- Eighths above 300 a minute (a dotted quarter above 100) are not read as beats, so a chosen 6/8 can come out at a wrong tempo there. Typing the tempo helps.
- 9/8 is not looked for.
- Bars of five and seven are not looked for without drums. When you choose 5/4 or 7/4, they are followed the same way.
