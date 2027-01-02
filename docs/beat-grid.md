# Bar grid: bars follow the tracked beats

A draft score needs bar lines that sit where a musician counts them. PopEx places them with a beat grid (`beat-grid-v1`, [`app/beat_grid.py`](../app/beat_grid.py)) built from the beats the audio analysis tracked.

## Why not one tempo

Earlier scores used a single tempo for the whole recording and started bar 1 at 0 s. A tempo estimate that is 1% off moves the bar lines by 4 beats over 400 beats, a whole bar in 4/4, and a recording whose tempo moves never fits. On the first real recording measured with the [accuracy scoreboard](accuracy-scoreboard.md), the reported tempo was 0.94% high while the tracked beats themselves were right; bars drifted 6 beats by the end and only 8.6% of them started on a real downbeat. With the beat grid the drift is 0.02 beats and every bar starts on a downbeat.

## How the grid is built

0. **Beats per bar.** The drums and bass decide when they clearly repeat every three or four beats. For each of 3 and 4, and for each of kick-like hits, snare-like hits, and bass-line note onsets (the bass stem, or the full mix's lowest line) with at least 8 hits near a beat, the accent contrast is how far the busiest beat position stands out from the average position, (busiest − average) / busiest. A waltz kick on every third beat scores high for 3 and zero for 4; a rock kick on 1 and 3 with snare on 2 and 4 scores for 4 and not for 3; a kick on every beat says nothing. When the drums and bass leave it open, the notes decide as in music without drums (0c), if they are at least 70% sure: three beats or four, since bars of two beats found in a song with drums are halves of 4/4. The contrasts are summed, and a meter is chosen when it scores at least 0.4 and beats the other by at least 0.25 (`meterSource: drums-and-bass`). With fewer than eight drum hits the notes decide first (see *Music without drums* below). Otherwise the analysis meter is used, and without one the score falls back to 4/4 and says so. The harmony stage uses the same decision, so chords and bars agree.
0c. **Music without drums** (`app/bar_path.py`, `meterSource: notes`; [how it works](free-bars.md)). Every tracked pulse gets a chance of starting a bar, from how the harmony, the low notes and the long notes compare with those around it. The bars are the likeliest path through the pulses: all two, three, four, six or eight pulses long, except where the tracker lost a pulse or counted one twice (`slippedBars`). Such a bar is divided evenly into its beats, so the bars after it are right again. When the tracker followed the off-beats, the bars are moved by half a beat (`offBeat`). Small trees say when the pulse was [the eighth note](free-bars.md#quarters-or-eighths): every other pulse is then dropped and the review notes name the tempo that was read first, or six eighths grouped in threes are written in 6/8. It needs at least 32 pulses and 40 notes. A time signature you chose keeps its beats per bar, a tempo you set is never halved, and a bar line you set is kept.
0b. **Your choice.** Beside the draft score, *Time signature* can be set to 2/4, 3/4, 4/4, 5/4, 7/4, 5/8, 6/8, 7/8 or 12/8 instead of *Detect from the recording*. The choice is saved with the recording and becomes part of the score's inputs, so the saved score is marked out of date until it is drafted again. Drafting again also re-hears the chords on the new bars: their saved grid version carries the choice, for example `beat-grid-v5+m68`. The score records `meterSource: musician` (schema 14) and `sources.meter`, and the recording page shows "(your choice)". For 6/8 the detected pulse is used when there is one; otherwise a tracked beat of 110 per minute or more is taken as the eighth note and a slower one as the quarter note. The first beat of the bar still comes from the recording. For a song in 7/8 or 5/8 see [there](#bars-of-five-and-seven). A tracker that followed the dotted quarter cannot be turned into 6/8 this way.

   **12/8** has the same pulse question as 6/8. Its grid is built as 6/8 and every two bars are joined into one bar of six quarter beats (twelve eighths). The drums cannot say which bar of each pair comes first: a 12/8 groove (kick on beats 1 and 3, snare on 2 and 4) repeats every half bar. So the pairing that puts more of the chord changes heard in the audio on bar lines than halfway through bars wins. Without such chord changes the first bar starts a pair, and a review note says the bars may be shifted by half a bar. When the second bar of a pair comes first, bar 1 opens with half a bar of lead-in. A 6/8 that is detected stays 6/8, because the same audio is just as correctly either; only [a song counted in four](#beats-that-divide-in-three) becomes 12/8 by itself. A detected 6/8 at 66 dotted quarters per minute or slower carries a note suggesting 12/8.
0a. **6/8.** When the drums and bass give three beats per bar, they are also checked for 6/8, where a bar is two beats of three eighths. A beat tracker follows 6/8 at one of three pulses, and each is turned into bars of three quarter-note beats, which last exactly one 6/8 bar:
   - *Quarter notes, on the kick's eighths:* snare hits and bass onsets fall 1.5 beats after the kick (on the "and" of beat 2) at least twice as often as on beats 2 or 3. Positions are counted on half beats within a three-beat cycle from the kick's most common position, so a doubled kick hit does not move it.
   - *Quarter notes between the kick's eighths:* the same, with the kick's most common position on a half beat. The grid moves by half a beat onto the kick.
   - *Eighth notes* (at least 110 per minute): the kick returns every six beats and seldom three beats later (at most a quarter as often), and most snare hits fall three beats after it. The grid keeps every other beat, the ones the kick falls on. A fast waltz's kick on every bar returns every three beats and stays 3/4.

   - *Without drums* (fewer than eight kick-like hits, as with a separated drum stem that is silent): the bass alone can mark the quarter-pulse cases. It needs at least eight onsets on each of two half-beat positions 1.5 beats apart (root and fifth on the two dotted quarters), together at least twice as many as on the positions of beats 2 and 3 of a 3/4 bar. The lower-pitched position is the downbeat. In the full mix, bass and chord attacks are usually heard as low hits themselves, so the drum rules apply there.
   - *Eighth pulse without drums:* a 6/8 tracked at the eighth note is written in 6/8 when the bars are six pulses long and group in threes (0c). When they come out three pulses long it cannot be told from a fast waltz with an alternating root and fifth bass, so it is not claimed; any score with three tracked beats per bar at 130 per minute or more that is not written in 6/8 says that the bars could be half of a 6/8 bar.

   With drums, at least eight kicks are needed. The score records `timing.compound` and is written in 6/8: MusicXML time signature 6/8 with a dotted-quarter tempo mark, and a MIDI 6/8 time signature. Note positions and durations are unchanged, since three quarter notes are six eighths.
1. **Tracked beats.** The analysis beat times are checked (finite, increasing, between 20 and 375 beats per minute, where the fastest are the eighths of a quick 6/8). Where the tracker skipped beats, evenly spaced beats are filled in.
1e. **Beats on the notes, without drums** (`app/note_beats.py`, since `beat-grid-v27`). The tracker listens for attacks in the sound, and without a drummer the loudest can be the consonants of a singer or a strummed off-beat. With fewer than eight drum hits and at least 24 notes, the same tracker therefore follows the notes that were heard. Every note is an attack as strong as its confidence, twice that below G3, and less when it is short. A tempo you set is followed on the notes too. Where you chose 6/8 or 12/8, their [eighths](free-bars.md#three-or-six) are followed (since `beat-grid-v28`). Beats you tapped and any recording with drums are used as before, and the analysis keeps the tempo it tracked in the sound.

   | Tracked beats lie on the beats or their halves | In the sound | On the notes |
   | --- | --- | --- |
   | 694 pop songs, heard by PopEx in four mixes | 82% | 95% |

   | Bar lines right, art songs played by sampled instruments, with three quarters of their true notes | In the sound | On the notes |
   | --- | --- | --- |
   | 231 in 4/4 | 61% | 68% |
   | 151 in 3/4 | 65% | 74% |
   | 124 in 6/8 | 31% | 24% |
   | 123 in 2/4 | 17% | 16% |
   | 758 in all metres | 43% | 47% |

   About half of the pop songs that are still missed seemed to have published beats that do not fit their notes. In fact the scripts read songs faster than 120 as 120 until Cycle 328. In 6/8 the two find the same eighths nearly always; which of them start a bar was decided badly either way until [Cycle 262](free-bars.md#three-or-six). Beats tracked in sound come about 30 milliseconds after the notes on them, and what reads the beats is made for that, so these come as late.
1a. **4/4 with drums** (`app/groove_bars.py`, model `groove-bars-v2`; [how it works](#bars-under-a-real-groove)). With at least eight kicks and snares, one decision covers both whether the tracker counted the beats or their eighths, and which of them starts the bar. Steps 1b and 4 are used for the rest: other meters, and music with too little to go by.
1b. **Beats counted twice as fast.** Trackers often count a slow song's eighths as beats. At 110 tracked beats per minute or more, every other beat is dropped when two things hold together. Nothing plays between the tracked beats: at most 8% of the drum onsets fall halfway between them, and at least 75% fall on them. And the bar takes eight of them: at least 85% of the snares share one place in every four beats, instead of falling on every second beat. Without drums, from 140 per minute, at most 18% of the notes may start halfway between beats, and the harmony must change clearly on one beat in eight and at most half as much four beats later. The snare or the chord change says which beats stay. Bars of three are only halved by the notes, in music without drums (0c). The review notes name the tempo that was read first.
1c. **A tempo the drums contradict.** Syncopated sixteenths can make a tracker count four beats where three are played. Two signs then show together, with at least 16 snares: fewer than 35% of them fall on every other beat (chance gives about 30%), and more than 30% of the note starts fall on thirds of a beat. The beat is then followed again in the recording at 3/4, 2/3, 4/3 and 3/2 of the tracked tempo, between 55 and 185 per minute. A tempo is taken only if at least 45% of the snares, and at least twice as many as before, fall on every other beat and at most half as many notes fall on thirds; among those that fit, the slowest. The score says which tempo it left and which it follows. Swing also puts notes on thirds, but its snare keeps the backbeat; odd bars lose the backbeat, but not onto thirds. The musician's own [tempo](#a-tempo-the-musician-sets) always comes first.
1d. **A tempo at which the beats stumble.** A tracker that counts four beats where three are played has to jump from one attack to the next, so its beats come now early, now late. When each beat's length differs from those around it by more than 2.5% of a beat on average, the beat is followed again at 3/4, 2/3, 4/3 and 3/2 of the tempo. Another tempo is taken when its beats stumble less than 0.6 times as much and the attacks on them are at least 0.95 times as strong. This needs no drums. Where the drums can say it (1c), they come first, because the snare also tells which attacks are beats. Of 299 test songs and 16 real recordings, 5 were followed at a wrong tempo that this mends, and none is changed that was right. A review note names both tempos.
2. **Steady or following.** If one straight line explains the beats (residual spread at most 30 ms), the grid is that line; this removes tracker jitter from a recording made to a click. Otherwise each grid beat lies on the parabola that best fits the eight beats before it and the eight after it, so the grid follows a tempo that moves. Up to `beat-grid-v6` this was a straight line, which cut the corners of a tempo that swings or slows down: in simulated performances with 20 ms of tracker jitter, beats were typically 35 to 67 ms off, against 8 to 14 ms now.
3. **Settle on the played beat.** Beat trackers tend to report beats a little late. When at least 16 detected drum onsets fall near grid beats, the grid moves by their median offset (at most a fifth of a beat). Off-beat onsets are ignored, so swung eighths do not pull the grid.
4. **Find beat 1.** In 4/4 this takes two steps.
   - *Which beats are strong.* Snare-like hits fall on beats 2 and 4, and chords and bass notes change on beats 1 and 3: every beat is scored by how much the transcribed notes in the half bar after it differ from those in the half bar before it.
   - *Half time.* When three quarters of the snares fall on one beat of the bar and three quarters of the kicks two beats away, the kick is beat 1 and the snare beat 3.
   - *Which of the two strong beats starts the bar.* A kick that plays beats 1 and 3 alike, as in most rock and pop, cannot say. The harmony usually can, even with two chords in every bar, because it moves further over the bar line than inside the bar. The change over two beats and over four beats, each relative to its average, are added with weights 1.6 and 1.2, as log odds. The weights were fitted on 615 stretches of POP909 songs whose two published sets of bar lines agree; there the harmony alone is right in 93%, and in 98% or more where it is sure. A kick counts only when its hits on the two beats differ by more than 35% of their sum, because a loud bass on beat 1 hides some; a smaller difference only breaks a tie.

   The score calls beat 1 confirmed when the strong beats win by at least 0.15 and the chosen one has a chance of at least 88%. Otherwise analysis downbeats are used, only when the analysis meter confidence is at least 0.5 and at least 80% of them agree. Failing that, bars start on the likeliest beat, which still agrees with the backbeat, and the score says that beat 1 is unconfirmed. A loop that moves further inside its bars than between them, such as C Am | F G, can still start on the wrong half; it is never called confirmed.

   In other meters, the position with the most kick-like and fewest snare-like hits and the clearest harmony change must win by at least 0.15. When only the harmony speaks, a review note asks to check it: a pattern with the root alone on beat 1 and other tones on beats 2 to 4 can make beat 2 look like the change.

   On 16 well-known pop songs that were left out of the fit (the dataset's MIDI arrangements played with sampled instruments, half of them starting in the middle of a bar), 87% of the bar lines are right from the full mix, against 62% before.
5. **Start of the recording.** A first downbeat within half a beat of 0 s starts bar 1. A later first downbeat means the recording opens with a pickup; the pickup then gets its own first bar, shown from 0 s. Bar 1 of the score is then the bar in which the first written note or drum hit lies, so silence before the music gets no bar. An upbeat keeps its bar, with rests before it.

Beats before the first tracked beat and after the last are extrapolated at the local tempo.

## Bars under a real groove

A plain beat says where the bar starts: kick on 1 and 3, snare on 2 and 4. Few drummers stop there. A kick between the beats, hi-hats in sixteenths, a snare on beat 3 or off the beat, and fills leave no single rule to go by, and a tracker may have counted the eighths of a slow song as beats.

1. There are twelve ways to count the pulses of the tracker in 4/4: four pulses to the bar, starting from any of them, or eight.
2. For each way, the whole song is laid over one bar. Every sixteenth of that bar gets the kicks, snares, other drums, bass notes and all notes that fall there. Every beat gets how far the harmony moves there, over half a beat to a bar, and how much bars seem to start there ([as in music without drums](free-bars.md)).
3. Small decision trees say how likely each way is, and the likeliest one is written. Whether the pulses are beats or eighths is asked [stretch by stretch](free-bars.md#long-songs) in a long song. From a chance of 75% on the score calls the bar start confirmed.

A tempo you set is kept, and only the start of the bar is looked for. A bar line, a time signature or beats you tap decide before any of this. Single bars of two beats are still found (see below).

The model (28 KB) is made by `scripts/train_groove_bars.py` from the notes, chords and bar lines of POP909 (MIT), with a bass and drummers that the script makes up, and with notes and hits lost, added and moved as in a transcription. Since `groove-bars-v2` half of the drummers play as people do, with soft strokes and bars that all differ ([the same ones](drum-voices.md#a-lively-drummer) that teach the drums), and every song that PopEx is measured with is left out; 718 songs remain.

Bar lines that are right, precision and recall combined, within 0.07 seconds, in percent, from the full mix:

| Songs | `beat-grid-v13` | `beat-grid-v14` |
| --- | --- | --- |
| 29 pop songs with syncopated grooves, fills and bars that vary | 54 | 89 |
| 32 pop songs with a plain beat | 85 | 85 |
| 20 graded songs | 82 | 82 |
| 14 jazz standards | 98 | 98 |
| 40 whole pop songs with syncopated grooves (within 0.12 seconds) | 63 | 93 |
| The same 40 songs with a plain beat | 95 | 92 |

Fifteen of the shorter songs got better and three worse, and one of the 40 whole songs lost its bars under a plain beat. In two of the three, both halves of the bar are alike in drums, bass and chords, and the wrong half was chosen. Bar starts called confirmed were right in 40 of 41 songs.

What `groove-bars-v2` changes, with songs it has not met (v1 had met most of them) and the drummers of the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove), who taught it nothing:

| Bar lines that are right | v1 | v2 |
| --- | --- | --- |
| 40 pop songs with real drummers, whole drafts | 92 | 95 |
| 40 pop songs with the made-up drummer, whole drafts | 96 | 97 |
| 48 more pop songs with real drummers, bars decided again in saved drafts | 89 | 92 |

That is a gain of one or two songs in each set. Models taught the same way with other chance numbers differ by about one song. Larger models did worse with real drummers. What is still wrong is mostly bars that start on beat 3.

**Near ties are slow songs.** A drummer in lively eighths looks much like one in quarters, but not the other way round. In 130 drafts of pop songs, four slow ones (54 to 61 beats a minute) were written twice as fast although both ways were nearly as likely: the odds of eighths against beats were 0.54 to 0.83. No song that was counted rightly as beats came nearer than 0.34. So the pulses are eighths from odds of 0.47 on (-0.75 in log odds). A stretch that fits neither way, as after a lost half beat, has no say. In 1,452 passages from songs the trees have not met, this misses 3 of 867 slow ones (20 with even odds) and halves 5 of 585 others (none). The review notes name both tempos, and [the faster one can be set](#a-tempo-the-musician-sets).

**No song with drums is written below 50.** Since `beat-grid-v82` pulses slower than 100 a minute are never taken for eighths. Of the kept drafts that were written at half the tracked speed, all eight below 50 were wrong, among them jazz ballads at 75 that were written at 38, and of those between 55 and 90 most are right. Of 209 kept drafts with such slow pulses the limit changes 12. Four of these have the right speed now and the others are still wrong. Drafted again from the sound, three of the four have all their bar lines right, and so have six jazz ballads made afterwards.

**A bossa nova is a near tie too, and no slow song.** Its kick is on beats 1 and 3 and an eighth before each of them, all the time. Since `beat-grid-v50` such a song stays at the faster tempo in a near tie. None of 522 pop songs, counted from their notes with a made-up drummer, and none of 217 other drafts changed. A bossa nova without a kick drum, or with another pattern, is judged as before.

**The kick of a samba** (`app/samba_kick.py`) is the same, twice as fast: on every beat and a sixteenth before it. A tracker often follows the earlier kick, or a moment between the two. Since `beat-grid-v54` the later of the two close kicks is the beat, when 60% of the beats have both and 85% of all kicks are there. What seems to be a samba below 82 beats a minute is a bossa nova followed at half its speed, and is written twice as fast. Snares between the beats, such as rim clicks, do not move the beat then. In 15 made-up sambas all bar lines are right now, and in 5 of the first 10 they were not before. They are written at about 100, two bars in one, as samba often is. In 23 made-up bossa novas 22 have the right tempo and bar lines; the last one has its bars start on beat 3. Of 522 pop songs one has such a kick, on its beats, and 178 other drafts stay as they were.

**A kick between the beats** (`kick_beside` in the same module). Dance music has its kick on every beat and the open hi-hat, chords and bass between them, and a tracker often follows those. Since `beat-grid-v75` the beats move by half a beat onto the kick where it plays between at least 60% of the tracked beats and on at most 35% of them. The snare has no say then, because an open hi-hat over a bass note can sound like one, and a bar of three that was found from the loudness of the wrong beats is forgotten. In 16 made-up dance pieces without a snare the tempo is right in all but one and 13 have at least 90% of their bar lines right. Before, the tempo was right in 8 and the bar lines in 2. In one of the others the kick was heard between the beats as well, so nothing is moved. Of 178 drafts whose beats were right, the rule touches three, all fast songs counted at half their tempo, where it chooses the other beat. In metal a cymbal on the beat hides many kicks, and there 47% and more are still heard on the beat.

Since `beat-grid-v76` the same holds for a kick that lies a sixteenth beside the tracked beats, when at least 80% of the beats have one there. A bass between the beats can sound like a kick, so that a kick seems to be on both sides. Then claps decide: when at least 85% of them, and at least 12, lie between the tracked beats and a kick is at 85% of these places, the beats move there. And beats that have a kick 85% of the time are not moved for a hi-hat that seems to swing. Of 24 made-up house pieces 19 have at least 90% of their bar lines right, and 16 before.

Since `beat-grid-v77` a kick that is as even as in dance music counts in four more cases:

- *It plays once in at least 80% of the beats, and 85% of all kicks lie within a fifth of a beat of one place.* Then that place is the beat, also where the tracker wanders a little, and hi-hats that seem to swing around another place do not overrule it.
- *The tracked beats go at another speed* (`steady_kick`). When 85% of the kicks lie on one even line of 83 to 194 beats a minute and three quarters of its places have one, that line is the beat. A kick on every other tracked beat is no contradiction, nor is one that plays twice in each, unless the beats are slower than 82.
- *The bass sounds like a second kick and there are no claps.* Then the side with more kicks is the beat, when it has one in 85% of the beats and at least 3 points more than the other. Metal can look the same, but it has a snare on more than four in ten tracked beats; with a snare on more than 28% nothing moves.
- *The kick is on at most 15% of the tracked beats.* Then half of the places between them are enough.

Of 131 kept drafts of techno, EDM, disco and house 113 have three quarters of their beats or more in the right place before the bars are found, and 97 before. Of 615 drafts of other music four more do, all of them swing, and none fewer. Most of the dance pieces were known while the limits were chosen. Of 16 made and drafted afterwards all have at least 90% of their bar lines right. What is left is mostly techno whose bass runs in sixteenths and sounds like a kick on all of them.

### Beats between the tracked beats

A tracker follows what is loud and even. Hi-hats between the beats can be both, and then every tracked beat lies half a beat beside a real one. None of the twelve ways fits such a song. So it is also counted in pulses twice as fast, where every other pulse lies between two tracked beats. Both sides stand in one count then, so their odds compare well. Every stretch of about 48 beats is asked by itself how much likelier bars are that start between the tracked beats, with the hits and notes of that stretch only. When they lead clearly on average (0.75 in log odds, a factor of 2.1), the beats move there. A review note says so.

Measured with the notes and made-up drummers of `scripts/train_groove_bars.py`: none of 399 passages that were tracked rightly is moved, and of 176 whose beats were put half a beat off, 97% get their beats back. With `groove-bars-v2`, none of 1,452 passages that were tracked rightly is moved, half of them with real drummers. Of 585 others, all are noticed. Before each stretch was asked by itself (`beat-grid-v34`), it was 98% with a made-up drummer and 87% with a real one. One of ten real recordings with drums was tracked this way; its chords now change on the bar lines.

Beats you tap stay, and a bar line you set on a tracked beat keeps the tracked beats.

## A beat that slips against steady drums

Most pop is played to a click. A beat tracker knows only coarse tempos, about 2.5 beats a minute apart. Now and then it locks onto one a few percent off, falls behind, and jumps a part of a beat every few bars. Then nothing is right, and a tempo you set does not help, because the tracker slips at the right tempo too.

Over a whole song the drum hits show a steady tempo to a tenth of a percent (`app/steady_drums.py`). PopEx looks up to 7% around the tracked tempo for the one whose sixteenths the hits fall on most sharply. Its beats take the place of the tracked ones only when

- the hits fall sharply on that grid (0.85 of 1 or more), and at least 0.3 better than on the tracked beats;
- the kicks and snares lie on its beats, and the snare on every other one.

In 160 test songs with drums the grid is at most 0.16 better, but for one, "Xiao ping guo", where it is 0.50 better. There 72% of the bar lines are right now (10 to 42% before) and the chords go from 74 to 87%. A song whose tempo moves, or that waits once in the middle, fits its tracked beats better and keeps them. The review notes say when the bars follow the drums, and a tempo you set is mended the same way.

Behind dense guitars the hits are never heard that sharply. Since `beat-grid-v86` rough hits will do if they stand 2.5 times as sharply on one steady tempo as on any that differs by a hundredth or more, and the snare has a larger share of its strokes on every other beat there than on the tracked beats: by 0.1, and 0.4 at least (`_snare_prefers`). Of 1,023 kept drafts with drums this changes 18. In 17 of them nearly every beat now lies where it was played, against 55 to 100% before: ten metal songs, three in hip-hop, three in house and electronic music and one over a guitar that swings. The other, a trap song counted at twice its tempo, stays as it was. In 24 songs made afterwards the rule changed nothing.

Sixteenths that swing, as in hip-hop, lie on sixths of the beat. Since `beat-grid-v81` such a grid is tried as well. There the hits have to fall 0.2 better on it than on the tracked beats. As hip-hop has kicks between the beats, the kicks and snares only have to point to one sixth clearly more than to any other, with at least a quarter of the kicks on it. The last condition keeps out a slow shuffle that is counted half as fast again. Of 855 kept drafts this changes seven, and all beats lie where they belong in each: five are hip-hop, and drafted again from the sound all their bar lines are right (62 to 91% before in the four that had been drafted with the version before).

## A tempo that the notes do not divide

Without a drummer, a plucked or syncopated pattern often has accents every beat and a half, or every three quarters of a beat. A tracker then settles on two thirds or four thirds of the tempo. Since `beat-grid-v91` PopEx asks the notes (`app/note_tempo.py`). At the real tempo they start on the beat, its halves or its quarters. How evenly they do is measured from 0 (anywhere) to 1 (exactly).

- A tempo with at least 0.3 stays. Any other is in doubt, and the beat is followed anew at 24 tempos from half to twice as fast.
- A tempo takes its place when the notes reach 0.45 there and lead by 0.25, and the bars fit no more than 0.5 worse than before. Of several, the one whose bars fit best is taken.
- Where the notes lie on thirds (0.4 or more), the beat may really be divided in three, as in 6/8. Then the new tempo also needs bars of four that fit better by 0.5.

It only looks at songs without drums whose bass does not walk, and never at a tempo you set or beats you tap. A song in doubt takes about a second longer per 30 seconds of music.

The limits were set on 19 made-up pieces of rock, fusion, guitar music, bossa nova, reggae and country without drums, and on 151 songs: 67 classical scores and 84 pop songs, as notes with a fifth of them missing.

| | Changed | Before | Now |
| --- | --- | --- | --- |
| The 19 pieces, drafted from the sound | 8 | 14 to 79% of the bar lines in place | 69 to 100% |
| The 151 songs | 1 | four thirds of the tempo | twice the tempo |
| 146 other pop songs | 3 | four thirds | twice |

Twice the tempo is then [judged as quarters or eighths](free-bars.md#quarters-or-eighths), as always. Of 18 pieces made afterwards, 9 had a wrong tempo; 6 of them are right now, and a guitar piece, a fusion piece and a shuffle stay wrong. Classical pieces in 6/8 and 9/8 keep their tempo. What remains wrong without drums are mostly bars that start between two beats, in reggae and funk.

## A tempo that nobody plays

Busy sixteenths, as in funk, metal or a fast guitar piece, can make a tracker count four beats where three are played, or five where six are. Such beats have nothing to do with the hits: the hits stand anywhere between them. Since `beat-grid-v37` PopEx notices that and asks the hits themselves (`beats_of_the_hits` in `app/steady_drums.py`):

- it looks only where the hits stand on the sixteenths of the tracked beats with a sharpness below 0.2 of 1. Songs that are tracked rightly, or at twice their tempo, have 0.35 and more;
- from 60 to 190 beats a minute it takes the tempo on whose sixteenths the hits stand most sharply, at least 0.55, or half of it where that fits nearly as well. Every eight seconds are judged by themselves, so the tempo may move;
- which sixteenth is the beat is decided by the kicks, the snares, a backbeat and the notes that start there.

In 40 pieces [made up in other styles](what-to-expect.md#other-styles), 13 were followed at such a tempo. In 12 of them the beats are right now, within a fiftieth of a beat in most places. Of 37 pop songs 36 keep their beats; the other one, tracked at 112 where 85 is played, gets the tempo that the snare gave it before. A tempo you set and beats you tap stay. The review notes name both tempos.

Whole drafts, tempo right and bar lines right, 8 pieces of each style:

| | `beat-grid-v36` | `beat-grid-v37` |
| --- | --- | --- |
| Fusion | 3 of 8, 46% | 8 of 8, 92% |
| Fast clean guitar, drums in half time | 2 of 8, 57% | 3 of 8, 74%; the others are counted at half speed |
| Metal | 4 of 8, 51% | 5 of 8, 62% |

**Fast metal** was still counted at two thirds of its speed until `beat-grid-v45`. Kicks in sixteenths at 180 beats a minute come every 83 ms, and where each one is heard is too rough to reach a sharpness of 0.55 there. So a tempo that stands out less sharply, from 0.15 on, counts as well, if it is four times sharper than nine in ten others and at least 70% of the snares lie on every other beat at that tempo, or at twice of it. Music in triplets has another tempo that stands out, but at most 52% of its snares fit it.

In 56 made-up metal songs, with the score step run again on their saved drafts, the tempo is right in 52 instead of 42, and in the 32 of them that were not used to set the limits 88% of the bar lines are right instead of 80%. No song got worse, and of 100 steady pieces in all styles 99 keep their bars and a metal piece goes from 15% to 100%. What stays wrong: songs whose snares are mostly not heard, or that have no drum part in the draft.

Where fills hide the backbeat, no tempo passed that test. Since `beat-grid-v85` the snare then chooses (`_tempo_of_the_backbeat`): of all tempos on which the hits stand at least half as sharply as on the best, and three times as sharply as on nine in ten others, it takes the one with the largest share of snares on every other beat. That share must be 0.07 larger than on the tracked beats, and 0.4 or more, as snares at random places reach 0.34. Afterwards a kick that gallops between the beats no longer moves them, as long as 70% of the snares lie on them (`snare_outweighs` in `app/samba_kick.py`). A kick that plays nearly only beside them is dance music, and still does.

In 1,023 kept drafts with drums this gives 12 metal songs their bar lines, 11 of which had been written at another or an uneven speed, and no song loses any. 24 metal songs made after that are all written at their own speed, two of them through this step. Songs in which no drums are heard at all stay as tracked, as do a few whose hits are too rough.

**Swung sixteenths**, as in hip-hop, lie on sixths of the beat, and these are also the sixteenths of a tempo half as fast again. Since `beat-grid-v80` such a tempo is only taken if the snare has more of a backbeat there than on the tracked beats (8 points since `beat-grid-v81`, before that not more than 6 points less). The tracked beats are evened out over a bar first, as a tracker is drawn to the same early stroke every time. Of the 38 kept drafts where the hits ask for such a tempo, the two it is wrong for have 18 and 25 points less of a backbeat there, and all others at least 16 points more. In a third, made later, the snare fits both speeds alike, and it was right at the slower one. Of 805 kept drafts two change, both hip-hop (of 51 such pieces): drafted again from the sound, 94 and 88% of their bar lines are right instead of none, and 99% of their chords instead of 59 and 43%.

**Triplets** do not stand on the sixteenths of their beat either, and four strokes at three quarters of the speed come as often as three to a beat. So most metal in 12/8 was written at three quarters of its speed. Since `beat-grid-v78` the tracked beats stay when the hits stand on their thirds (a sharpness of 0.4 and more) and at least 70% of the snares have a backbeat there. In the kept drafts where the tempo of the hits was taken, that is 89% and more where the tracked tempo was the right triplet tempo, and at most 56% in all others with hits on the thirds.

A tracker may also follow the second or third stroke of the triplet, or slip from one to another. Then the kicks, the snares and the backbeat say which of the three is the beat (`beats_of_the_triplets`), for every 16 beats by themselves. A slip needs at least four snares there, and drums that fit much better. Nothing moves when less than 15% of the beats lie beside the played ones.

Of 754 kept drafts of all styles 11 change, all metal in triplets, and in each at least 89% of the beats are right now instead of 34%. Most of these were known while the rule was made. Of 8 pieces made afterwards 7 have all their bar lines right, and 4 had their beats right before. The one that is still wrong has hits too rough to show the thirds.

## Swing, and sixteenths that run on

Trackers and the trees that [read a groove](#bars-under-a-real-groove) know pop best. Two kinds of music were counted wrongly because of that until `beat-grid-v38`.

**Swing** (`app/swung_beats.py`). A ride cymbal plays long and short strokes, the short one two thirds into the beat and nothing one third into it, and a bass walks on every beat. A tracker may follow every other beat, three beats for every four, two for every three (tried since `beat-grid-v49`, mostly in 3/4), or the short strokes. All of these are related to the played beat by thirds, so PopEx tries the four tempos, moves the beats by a third stretch by stretch where that fits better, and takes the way under which

- at least three quarters of the drum strokes are on the beat or two thirds into it, at least a tenth on the latter, and at most a tenth on the first third or on the half;
- at least 40% of the beats have a bass note, even and odd beats alike.

Two exceptions since `beat-grid-v56`, both only where at most 4% of the strokes are on the first third. A busy drummer adds strokes that swing does not explain, so 65% on the beat or two thirds into it are enough when the bass plays at least 55% of the even and of the odd beats. And where at least 90% are, a bass that is heard on only 20% of every other beat still walks. Of 36 made-up pieces with a ride cymbal and a kick or a snare four change: their bar lines are right in 0, 0, 8 and 74% of the cases before, and in 100, 100, 69 and 86% now. The 338 other drafts at hand stay as they were, among them all shuffles, slow blues and tangos. 8 of the swing pieces and 8 shuffles and slow blues were made after the limits were set, and none of them changes.

**Jazz without a drummer** (`app/walking_beats.py`), such as a piano or a voice over a walking bass, has no strokes that a tracker could hold on to, so it often counted half or three fifths of the beats. Since `beat-grid-v90` the bass gives the beat there. From its longest even row a line is led along the bass notes, forwards and backwards, and drawn a little to each of them. It is the beat when

- it goes at 90 to 250 a minute, at least 70% of the bass notes are on it, and it has a bass note on at least 60% of its beats;
- at least 82% of the bass notes differ from the one before;
- the other notes swing: at least 10% of them come about two thirds into the beat, at most 6% around the first third and 10% around the half, and at least three quarters are on the beat or on the short stroke.

A tempo that the musician set is kept, and the line is used when it goes at that tempo. The metre and the first beat of the bars then come from the chords, as below.

Of 8 made-up pieces without drums that were used to set this, 3 had the right tempo before and all have it now, with all bar lines in place. Of 8 others 6 have the right tempo and 96 to 100% of their bar lines. In the other two the bass is heard too roughly and the tempo stays wrong. Of 1,119 drafts of all styles, with their drums left out of sight, the line is found in 117: in 114 at least 90% of it is on the beat, in two swing pieces 86%, and in one disco piece it counts two for each of them. In 121 classical scores, each played at six tempos, it is found in none.

**The bars of swing in 4/4** come from its chords (`app/walking_bars.py`). Cymbals and a walking bass are much the same on every beat, so drums say little about where a bar starts. Chords begin on beat 1 or 3, and there the bass has the root. So since `beat-grid-v87` the [chords over a walking bass](audio-chords.md#over-a-walking-bass) are read four times, once for each beat that may be the first. The bars move to the reading that explains the notes best, if it leads the three others and the bars found before by 2.5. Every place where those do not go on evenly, as at a bar of two beats, costs them 3, because jazz seldom has one. Where the lead is smaller, and where the musician set a bar line or a shorter bar, nothing changes.

Of 31 made-up swing pieces drafted from the sound, 6 had the right beats and wrong bars, with 0 to 76% of the bar lines in place. Now they have 97 to 100%. Of 1,027 other drafts of all styles three more are right, two slow blues and a bop piece. No right bar line was lost; two pieces in 5/4 that are written in 4/4 stay wrong. The bars of 133 drafts are now called sure, at 96% on average, and 98 of them were called unsure before. In none of them do the bars start on a wrong beat throughout. In one, where a beat is lost inside the song, 72% of the bar lines are in place.

**Three beats or four** (`three_or_four` in the same module). Since `beat-grid-v89` the chords over a walking bass are also read in bars of three and of four, and the metre whose best reading leads by 5 is written, whatever the drums suggest. In 35 made-up jazz waltzes three leads by 6 to 37. In 169 pieces in 4/4 whose bass walks it never leads by more than 0.2, and in most of them four leads clearly. The limit was set on these. In 15 pieces in 5/4 and 7/4 neither leads by 5, so nothing changes there. The drums had nearly always been right: of 1,147 drafts of all styles one changes, a country piece with a snare in sixteenths that was written in 3/4. It has 100% of its bar lines now, 24% before.

**A jazz waltz** has its bars from the harmony. A cymbal, brushes and a hi-hat under the foot sound much alike on every beat, so their kicks and snares say little about the bars. Until `beat-grid-v47` swing in 3/4 was often written in 4/4, or with every bar line on the wrong beat. Now, where the drums and the bass do not clearly repeat every three or four beats, the trees that [find bars without drums](free-bars.md) say which of the two it is, and in 3/4 they also place the bar lines. In 12 made-up jazz waltzes 90% of the bar lines are right, 45% before, and in 8 more, made afterwards, 94%, 59% before. Swing in 4/4, shuffles and straight waltzes keep their bars.

**A jazz ballad** has a bass on beats 1 and 3, and a tracker may count three beats for every two, or the thirds of the beat. Until `beat-grid-v51` the long and short strokes then passed for 6/8, 3/4 or 6/4. Now the same strokes say the beat between 45 and 80 beats a minute when at least 90% of them are on the beat or two thirds into it, at most 4% on the first third or on the half, and the bass plays on at least 60% of every other beat. Notes on the first third do not turn swing into 12/8 any more. In 10 made-up ballads 9 are written in 4/4 at their own tempo, none before, and the other one has hardly any drums that are heard. Songs in 12/8 play the first third too: 15 pop songs in threes with drums, 7 rock songs in a slow 12/8 and 289 drafts of other music stay as they were.

Straight music, full triplets and a quicker shuffle whose bass does not walk fit none of them, and nothing above 240 beats a minute is written.

**Running sixteenths** (`running_sixteenths` in `app/groove_bars.py`). A hi-hat in sixteenths under a snare on beat 3 alone, as in metal and fast guitar music, looks like thirty-seconds of a slow song with a backbeat. From 110 beats a minute on, the tracked beats are taken for the beats when at least 12% of the strokes are on the second and fourth sixteenth. Pop songs whose eighths were tracked as beats have 3% at most.

**A slow shuffle** (`app/slow_shuffle.py`), as in a slow blues, is where trackers follow twice the speed, three beats for every two, or wander in between. Since `beat-grid-v57` the backbeat says the beat between 45 and 85 a minute, whatever was tracked. The longest row of evenly spaced snares is taken as beats 2 and 4, with a few ghost strokes or lost snares allowed. The rest has to agree: a kick between most of them, a bass note on most even and most odd beats, and at least 85% of all strokes on the beat or 0.58 to 0.84 into it, where the short stroke of a slow swing lies. Where no hi-hat is heard, 95% have to be on the beat. A review note names the tempo that was tracked.

Of 52 made-up slow blues drafted from the sound, 12 had a wrong tempo before and none has now. 13 of them were made after the limits were set: 11 were right before, and all are now. Of the 12, 9 have a hard swing with the short stroke at 0.78, which was 29 of the 52. In two pieces the bar lines are two beats off. 367 other drafts keep their tempo and bar lines, among them slow songs in 12/8, soul and reggae.

**A snare on every beat** (`snare_on_every_beat` in `app/steady_drums.py`). Fast metal and punk can be followed at half their speed, such as 90 for 180. Then the snare is on every beat, or on every "and". Since `beat-grid-v47` a song at 95 or less is written twice as fast when there are at least 0.7 snares a beat, 70% of them lie one beat apart, and fewer than 70% fit every other beat. Since `beat-grid-v55` each half of these snares must also be at least 35% of them. In 22 songs where the rule is right it is 44% or more; in pop song 752 ghost notes made up 28%, and it was written at 188 instead of 94. Swing is judged first by its own rule. In 178 drafts of all styles this changed two metal songs, both rightly: from no bar line right to all. A slow song that really has a snare on every beat is written too fast now. The review notes name both tempos.

Punk goes up to 220. Since `beat-grid-v51` tempos up to 220 are looked for (190 before), and a song between 95 and 110 is also written twice as fast when its kick plays halfway between the snares in 45% of the beats or more, and with a snare in 5% of the kicks at most. Soul with a snare on every beat looks the same but for its kick, which has 8% or more. In 16 made-up punk songs above 190, 15 have the right tempo and bar lines now, none before. 18 soul songs and 178 other drafts keep their tempo. Metal above 190 often has its kicks with the snare as well and is still written at half its speed.

Whole drafts of [made-up pieces](what-to-expect.md#other-styles): the tempo is right in 14 of 14 swing pieces (5 before) with 92% of the bar lines, and in 14 of 14 fast guitar pieces (3 of the 8 measured before) with 96%. Of 34 pop songs and 8 rock pieces none changed. The rules were set on the pieces that they are measured with, so expect less of real recordings. The review notes say when the beat was followed differently at first.

## A beat that slides to the side

Real drummers are not as sharp as a click, so the steady grid above does not mend their songs. There the tracker can slide once: under a syncopated passage it leaves the beat, wanders for a few beats, and goes on halfway between the beats at the right tempo. Every bar line after that is half a beat off.

Such a slide shows in the tracked beats alone (`app/slipping_beat.py`): eight beats as even as a click, up to twelve that wander (six until `beat-grid-v45`), and eight even beats at the same tempo (within 2%), where the line through the first eight misses the line through the others by 0.4 to 0.5 of a beat. A tempo that moves, or a band that waits a little, looks different and is left alone. So is a song with more than four slides: the tracker found nothing to follow there.

The beats cannot say which side is the beat. So each side is offered, with the rest of the song moved onto it, and the trees that [find the bars](#bars-under-a-real-groove) judge every even stretch by itself. As for [beats between the tracked beats](#beats-between-the-tracked-beats), the stretch is counted twice as fast, so that both sides stand in one count. The beats move only when one side is clearly likelier than what was tracked (0.5 in log odds, summed over the stretches that move). The score then says that the beat slid.

How sure that is was measured by putting a slide of half a beat at a random place into the tracked beats of 111 drafts that had none. In 163 of 222 cases the slide was found. 142 of these were mended (124 in Cycle 330) and 6 were moved to the wrong side; those were wrong before too. Turned around, right beats would not have been given up in any of the 163. In 130 drafts of pop songs the slide happened by itself in 7. Four were mended, one was wrong for other reasons too, and two that were right stayed as they were. In whole drafts of 40 songs with real drummers, this took the bar lines that are right from 86 to 92%.

Since `beat-grid-v46` a side is also enough when it is clearly likelier than the other side (by 0.5 as well) and the music hardly speaks against it. That holds only where the tracker wandered for three beats or more, because then it lost the beat. A real bar with half a beat less, such as one of 7/8, is followed at once and still needs the full proof. Tried on 47 made-up and pop drafts with three random slides each, over two to ten beats, 125 of 141 are mended instead of 100; 3 go to the wrong side, where before none did, two of them in swing. Real skips of half a beat, put in the same way, stay as often as before (133 of 141). Five of 56 metal drafts, where the slide happened by itself, have more bar lines right (four of them 96 to 100% instead of 33 to 67%), and one swing piece goes from 78 to 100%. No other draft of 172 changed for the worse.

Stretches of fewer than 20 beats have no say, so a slide near the end of a song can stay. Music without drums, 6/8 and 12/8 by choice, and beats you set or tap are not touched. Older drafts are mended when you draft them again.

### Onto the sixteenth beside it

Over running sixteenths, as in fusion and fast guitar music, the tracker can also glide a sixteenth to the side for some bars. Since `beat-grid-v39` the groove shows it (`app/sixteenth_slip.py`): the places of snare, kick, bass and notes within four beats are counted for every eight beats and compared with those of the whole song, as tracked and a sixteenth earlier or later. The likeliest path through the song says where the beat lies, with a cost for every change. If the snare falls clearly on one sixteenth of the beat, that one is the beat. Swing is left to [its own rule](#swing-and-sixteenths-that-run-on).

In 100 drafts of made-up pieces and pop songs three had such a glide. Their bar lines rose from 38, 58 and 88% to 100%, and the 97 others stayed as they were. Most trackers' mistakes cannot be foreseen from three cases, so a glide was also put at a random place into every draft. Where that did harm to bar lines that were right before, 39 of 64 drafts were mended, 4 got better, 21 stayed and none got worse. Most of those that stay are swing, or had their beats taken from the drum hits.

### The whole song on another sixteenth

In funk with many ghost notes, kick and snare lie as often on another sixteenth as on the beat. Then the whole song can be counted at the right tempo with every beat a sixteenth or half a beat aside, and no bar line is right. Since `beat-grid-v83` the trees that weigh whole bars (see [Bars under a real groove](#bars-under-a-real-groove)) are asked once more at the end, for the beats as they are and for those a quarter, a half and three quarters of a beat later. The beats move only if likely bars are found there (log odds of 0.5 or more) and they are likelier by 1.5 or more than those the score would have had. Swing and a beat that carries a bar line set by the musician stay.

In 894 kept drafts with drums, five move: three funk songs and two metal songs, all from beside the beat onto it. In the drafts that would have been moved wrongly the odds were 0.29 at most. Of 17 funk pieces made after that, six had their beats aside. Five of these now have 94 to 100% of their bar lines, and the sixth, with odds of 0.38, stays wrong. The pieces are made up, so real funk may differ.

Dense metal often has no likely bars on any sixteenth, as its kicks run on all of them. Then the snare decides since `beat-grid-v84` (`backbeat_between` in `app/steady_drums.py`): if it plays a backbeat halfway between the beats, they move there. Claps between the beats of dance music look alike, so a kick on most beats forbids it: fewer than 60% of the kicks may be there and 15% must be on the second and fourth sixteenths. With a snare between nearly every other pair of beats, up to 70% of the kicks may be on them.

In 964 kept drafts with drums this corrects eight songs, all metal, and no other gets other bar lines. Of 33 metal songs made while the rule was tried, 28 were followed at their own speed. 25 of these have 96 to 100% of their bar lines. The three others have 88, 71 and 43%, as their beats also slip inside the song. Five songs are written at another speed.

## A song that stops

A song that goes silent for a few seconds hardly ever does so for a whole number of beats. A tracker that wants an even beat all the way makes up for it by bending the beats before the silence, by up to half a beat, and nothing says whether the count went on.

Since `beat-grid-v40` a silence of 1.5 seconds or more in a song with drums is made a little shorter or longer while the beats and bars are looked for, and has its real length again in the score (`app/stops.py`). What sounds keeps its times.

- The beat is first followed anew after the silence (`app/analysis.py`), where the music goes on for at least eight seconds on both sides.
- How long the silence has to be, the groove says. Kicks, snares, other hits, bass and notes of the twelve seconds before and after are compared at every distance within two bars. The distance at which most strokes meet is taken if it is clearly better than the one the beats say (1.2 times as good, and 1.5 times if the beats on one side would lie aside).
- Then the beat is followed once more through the whole song, with the silence as short as it can be, so that each side helps the other. If the tempo turns out to be another one, the silence is fitted again.
- When the bars are found, a bar of two or six beats costs little where the music goes on.

A review note names the place. This was measured by putting a silence of 1.8 to 6 seconds at a random bar line into 100 made-up pieces and rendered pop songs. In 51 of them at least 85% of the bar lines were right before, and 86 are now. On average 86% of the bar lines are right, 73% before. Without a silence, all 100 stay exactly as they were. A swing groove sounds much the same from beat to beat, so there the count can still be a beat off after the silence; in some metal pieces the tempo is wrong with and without it. These songs repeat their drum pattern exactly, and real drummers do not, so expect less of real recordings. Music without drums is left to [its own rule](free-bars.md), and beats you tap are never moved.

## A song that changes its tempo

A tracker looks for one tempo. Where a song with drums goes on faster or slower, its beats are wrong on at least one side, and so are the steps that count them. Since `beat-grid-v42` such a place is found first (`app/tempo_changes.py`), without knowing any beat:

- In the twenty seconds before and after every moment it is counted how long after each stroke the same is played again, for kick, snare, other hits, bass and notes each by itself. At one tempo both sides give the same picture. After a change one is a stretched copy of the other, and the stretch says how much faster it goes.
- A change counts from 4%. Stretching must make the two sides clearly more alike (by 0.15 of 1), and by more (0.4) beyond 28%, since a rhythm in threes over one in fours looks like that.
- The place is the stroke from which on the groove goes on in its bars. If the song repeats itself at least 1.05 times as exactly when the tempo changes over 3 seconds or more, it is written so, in eight steps.

Everything after the change is then stretched to the tempo of the start while the beats and bars are looked for, as with [stops](#a-song-that-stops), and gets its real times back in the score. Up to three changes are looked for, at least twenty seconds from the start and the end, and ten from one another. A review note names the places. A tempo or beats that you set are followed as before.

Measured with made-up pieces and rendered pop songs, share of bar lines that are right on average:

| Songs | Before | Now |
| --- | --- | --- |
| two pieces at different tempi joined at a bar line, 25 pairs not used while this was built, drafted from the sound | 68% | 87% |
| one piece that gets 5 to 12% faster or slower over 20 seconds, 50 songs used while this was built | 86% | 95% |
| the same over 8 seconds, 50 other songs | 80% | 97% |

Of 100 pieces without such a change, 99 stay exactly as they were. The hundredth is a pop song that really goes from 60 to 63, and keeps all its bar lines right. Some songs get worse: of the 25 pairs, one swing pair (97 to 84% of its bar lines). Half or twice as fast is not told apart from the same tempo, and a few large changes are missed. The score still carries one tempo mark, and the exported MIDI file one tempo.

## Bars of five and seven

Songs in 5/4 and 7/4 are common in fusion and progressive metal. Up to `beat-grid-v40` they were written in 4/4 unless the time signature was chosen. Kick and snare gather on one beat of three or of four, but in these songs on neither.

Since `beat-grid-v41` a song with drums is also laid over itself a few beats later (`app/odd_metres.py`). Kick, snare, other hits, bass and the notes by their name are each counted in sixteenths of a beat. What is played falls together best after one whole bar, and after two.

- Five or seven beats per bar are taken where the likeness after one and after two bars is at least 0.1 (of 1), and on average 0.05 more than after any other count.
- A slow song whose eighths were followed as beats (96 per minute or faster) falls together after 10 or 14 of them. It is written at half that tempo, and a review note says so. A tempo you set is kept.
- Bars start where the harmony changes. The kick has no direct say, since in so long a bar it also plays inside it. What each beat looks like by the signs of [bars with drums](#how-the-grid-is-built) counts a tenth, which settles ties with the beat before.
- Beats that were followed halfway between the real ones are moved by half a beat where at least 70% of the snare hits and the harmony say so.

The last two hold for a 5/4 or 7/4 that you choose, too, and where the song also sounds like it, so does the halved tempo. Any choice under *Time signature* wins over what is heard.

To measure this, beats of made-up pieces and rendered pop songs in 4/4 were repeated or left out until every bar had five or seven. Of 76 such recordings drafted from the sound, 66 get the right time signature, and in 62 at least 90% of the bar lines are right. About two thirds of them were at hand while this was built. Before, all were written with three or four beats. None of 200 recordings with three or four beats is taken for five or seven, and the 100 pieces themselves keep exactly their bars. Songs cut together this way repeat more exactly than a band does, so expect less of real recordings. The ten that are missed are mostly swing and metal.

**7/8 and 5/8** (`bars_in_one` in `app/odd_metres.py`). Up to `beat-grid-v57` a song in 7/8 was written in 7/4, with two bars in one or even four, and often with bar lines in the middle of the real bars. Such a song already repeats after half or a quarter of the bar that was found: there it is 0.37 to 0.67 (of 1) alike in the 13 made-up songs in 7/8 this was built with, and 0.10 at most in 22 songs in 7/4 and 5/4, where not even the hi-hats meet. Since `beat-grid-v58` the shorter bar is taken when it is at least 0.2 alike and at least 0.6 times as much as the long one. Seven of its pulses at up to 200 a minute are quarters, as in a song in 7/4 that was followed at half its speed. Faster ones are eighths, and each bar has 3.5 beats in quarters. It starts where the harmony changes. Beats at the start that the tracker stumbled over are counted back from where they become even.

In 22 songs in 7/8, those 13 among them, 95% of the bar lines are right on average, 35% before, and in 19 at least 90%, none before. Nine were made after the limits were set; six of them have every bar line right and the others 75, 83 and 91%. No song in 3/4, 4/4, 5/4 or 7/4 at hand gets such bars by mistake. All are played by sampled instruments. *7/4* and *4/4* can be chosen instead of it, and the bar lines move by eighths.

*7/8* and *5/8* can also be chosen under *Time signature*, for a song without drums or where the repeat is not heard (`_in_chosen_eighths` in `app/score_api.py`). Bars that the drums do show are kept. Otherwise half a tracked beat is one eighth, and the bars start where the harmony, the bass and the drums fit best, or on the bar line you marked. With *Tap every beat* the first tap starts a bar: tap even quarters, every eighth, which taps faster than 200 a minute are taken for, or since `beat-grid-v73` the groups of the bar, such as 2+2+3 or 3+2 (`tapped_eighths` in `app/tapped_beats.py`). Uneven taps are read in eighths, with each bar starting on a tap. Measured on the 7/8 and 5/8 parts of 46 made-up recordings, each played twice in a row and tapped by a program with 20 ms of spread: of the bar lines tapped in groups 91% are right in 7/8 and 95% in 5/8 with drums (13 and 21% before), 61 and 70% without (14 and 22% before). What is left over without drums also goes wrong with even quarters: the taps are moved to the wrong notes, an eighth away. With too few beats the draft stays in 4/4 or 3/4 and says so. In the same 22 songs with their drum events taken away, 70% of the bar lines are right on average when 7/8 is chosen, 17% without the choice, and in 11 at least 90%. In four of the others the tempo is wrong and has to be set as well. In the other seven the tracked beat slides by an eighth somewhere in the song, so the bars before or after that start on a wrong eighth; *Tap every beat* helps there.

A song that changes to such bars for a while has [parts](#parts-with-different-time-signatures).

## Parts with different time signatures

Some songs play a verse in 4/4 and a middle part in 3/4, 5/4 or 7/4. Up to `beat-grid-v42` one time signature was written for the whole song, so the bar lines of at least one part were wrong.

Since `beat-grid-v43` a song with drums is cut into bars of three, four, five or seven beats (`app/sections.py`), and every way to cut it is weighed at once. A bar is likely where what is played in it comes again one bar earlier or later, by the same strokes and notes as for [bars of five and seven](#bars-of-five-and-seven), and where its first beat looks like the start of a bar. Another length than the bar before costs something, so a song in one time signature keeps it.

- A part in 7/8 or 5/8 is first found with two of its bars in one of seven or five beats. Since `beat-grid-v69` such a song is cut once more in eighths, where a bar can have half of that as well (`_with_eighths` in `app/score_api.py`), so the part gets bars of 7/8 or 5/8 where it repeats after each of them. Before, every second bar line was missing. To measure this, a middle part of 13 or 14 bars in the sound of 15 made-up rock, metal and guitar pieces in 4/4 was cut to seven or five eighths and drafted from there: in 36 of 46 songs at least 85% of the bar lines are right, before in none. Of the others, most are metal. Parts in 5/4 and 7/4, and 100 songs in one time signature, keep their bars. Songs cut together this way repeat more exactly than a band does.
- A bar line that you set in such a song may lie between two beats, as every second one of a part in 7/8 does (since `beat-grid-v70`).
- A part lasts at least four bars. What is shorter is left to [a single shorter bar](#a-single-shorter-bar).
- The longest bar is the time signature that the score carries. The bars of the other parts are saved as shorter bars, and the sheet, MusicXML and MIDI print a time signature at every change. A review note names each one with its first bar.
- [Moving the bar lines](#bar-lines-the-musician-sets) keeps the parts: one bar starts at the beat you marked, and the others are cut again around it. This can leave a part before or after it as it was.
- A time signature that you choose holds for the whole song: the parts are then not looked for.
- You can set the parts yourself since `beat-grid-v71`, in any song that is not counted in 6/8 or 12/8: see [below](#a-change-of-time-signature-set-by-hand).
- They are looked for among [beats that you tapped](#beats-the-musician-taps) too, since `beat-grid-v68`, and the first tap starts a bar. Checked on the note events of 45 made-up songs with drums, whose 14 middle bars were cut to three beats or stretched to five or seven (135 songs), tapped by a program with 20 ms of spread: on average 92% of the bar lines are right, 57 before, and at least 85% of them in 114 songs, none before. The 100 songs in one time signature that were tapped the same way keep their bars. Real songs repeat less exactly.
- [A shorter bar](#a-single-shorter-bar) marked in such a song counts for its own part (`bars_with_marks`), and the other parts keep their bars. With the bars before it right, those after it are counted from its end up to the next part; with the bars after it right, those before it are counted back to the start of the part. What is left over where two parts meet is a bar of its own. So when several parts start on the wrong beat, each one can be put right with a mark of its own. Up to Cycle 443 one mark turned the whole song into one time signature.

To measure this, a middle part of 16 or 12 bars in 83 pieces in 4/4, in six styles, was changed to three, five or seven beats, and the songs were drafted from the sound. On average 85% of the bar lines are right, 58 before, and at least 85% in 59 songs, none before. Of these, 60 were at hand while this was built; in the 23 others it is 86%, 58 before. Three songs get worse: the parts are found, but their bars start on another beat. Marking one bar line then brings the average from 90 to 93% in the 73 songs whose parts are found. The 100 pieces in one time signature keep exactly their bars, and of the 76 songs wholly in five or seven as many as before get their time signature (66). 7/4 played as four and three is the one most often cut at the wrong beat. Songs cut together this way repeat more exactly than a band does, so expect less of real recordings.

### A change of time signature set by hand

Under **A change of time signature** you say from which bar on the song is counted in 2/4, 3/4, 4/4, 5/4, 6/4, 7/4, 5/8 or 7/8. It holds up to the next change. Set the first change, draft again, and then set the bar where the song goes back.

- Parts that PopEx found are kept, with the change added among them. A shorter bar that you marked inside the new part is forgotten.
- The choice is saved as moments in the recording (`parts` in the saved shorter bars), apart from what was heard. Each part starts on the nearest half beat of the beats followed, and its bars are counted from there (`bars_in_parts` in `app/sections.py`). What is left over before the next part is a bar of its own.
- Moving the bar lines moves all parts. A time signature for the whole song, or "Detect again" there, takes them away. Each change can be removed on its own.
- In a part in 7/8 or 5/8 you can [tap](#beats-the-musician-taps) as you feel it: every quarter on through the bars, one, two, one-two-three, every eighth, or quarters with a short last one. Since `beat-grid-v72` the taps of such a part are read in eighths, each bar starting with a tap, and the quarters are counted on between them (`even_taps` in `app/tapped_beats.py`). Set the part as well, because without it every tap counts as a quarter. On the 46 songs below, tapped by a program with 20 ms of spread in these four ways, 96 to 100% of the bar lines are right on average. Before, it was 97 to 100% for even quarters and 66 to 71% for the other ways. A person taps less evenly than the program.
- The setting mends bars, not beats: where the tempo is wrong or the beats are followed badly, set the tempo or tap the beats first.

Measured on the 46 songs above, with a middle part in 7/8 or 5/8, with both changes set where they are (within 0.03 s). With drums, at least 85% of the bar lines are right in 37 songs, 36 before. With the drum notes taken out, where nothing is looked for, the tempo is right in 24 songs; in those on average 84% of the bar lines are right, 42 before, and at least 85% in 16, none before. In the 22 others the tempo has to be set first.

## A tempo the musician sets

The tracker sometimes hears the wrong tempo: half or twice the real one, or four thirds of it when the drums play syncopated sixteenths. Then every bar is wrong, and no later step can repair it. Under **Tempo** beside the draft score the musician types a number (30 to 300) or taps the beat at least four times.

- Drafting again runs the same tracker on `analysis.wav` with that tempo, then once more at the tempo of the beats it found, so a tapped number may be a few percent off. The saved analysis is not changed. When no steady beat is found near your number, the tracker settles on another tempo; the review notes then say which one the bars follow.
- With drums, PopEx first looks at the tempo it finds by itself. When your number is at most 4% beside it, the draft keeps its beats and bars (since `beat-grid-v64`); at twice or half of it, the beats are divided or joined and only the bars are looked for again. Until then the sound was always followed anew, without all that the drums say about swing, slow shuffles or stops, so a right draft could be lost by typing its own tempo. In 288 made-up songs of many styles at least nine in ten bar lines are right in 218 without a number. With the real tempo typed it was 190 and is 255 now.
- Without drums, half beats are followed up to 110 beats a minute (since `beat-grid-v63`), and the bars say which of them are the beats. Following whole beats in a slow song, the tracker lost half a beat wherever syncopated notes led it between them. In 98 pop songs (POP909) drafted from the sound without their drums, 80% of the bar lines were right with the real tempo typed and 83% are now. With the time signature and one bar line given too, it was 91 and is 98%: at least nine in ten bar lines are right in 94 of these songs instead of 73. In 143 one-minute passages of classical scores (notes only) the same went from 92 to 103. When nothing of this is typed, nothing changes.
- The number means beats as the musician counts them: dotted quarters when the time signature is 6/8 or 12/8. Setting a tempo on a score written in 6/8 or 12/8 keeps that time signature as a choice too. With an automatic time signature, bars are not read as 6/8.
- Twice and half the drafted tempo are one click away, since that is how a tempo is most often misheard. They are not offered in 6/8 and 12/8 or for beats you tapped.
- The beat is not halved, but it moves by half a beat when more than two thirds of eight or more snare hits fall between the beats.
- The score records the number as `sources.tempo`, and the heard chords as `+t100` in their grid version.

## Beats that divide in three

In a slow ballad in 12/8 a tracker follows the slow beat and finds four of them in a bar, so the song looks like 4/4. Its other notes start a third or two thirds of the way to the next beat. Up to `beat-grid-v16` some became triplets, most were squeezed onto eighths, and some songs were taken for a shuffle.

Once the bars of a song in four (or two) are settled, the places of its notes within the beat are counted (`app/beats_in_threes.py`). The song is in threes when at least 60% of the notes between the beats lie on a third of the beat, at least 10% on the less common of the two thirds, at least 24 in all, and the beat is no faster than 145 per minute (120 until `beat-grid-v78`, [see below](#fast-triplets)). Every beat then becomes a dotted quarter, and four of them a bar of 12/8. A song that also has bars of two beats is written in 6/8, so that these are whole bars too. The start of the bar stays where it was found. Where a whole bar of 6/8 would lie before the recording, it is left out since `beat-grid-v53`. Before, such a song got no score at all. *4/4* under *Time signature* writes triplets instead.

The three groups lie far apart. In the drafts of the pop songs in threes that were counted in four, 19 to 35% of the notes between the beats are on the less common third. In four shuffles it is at most 2%, and in the 550 other drafts at hand the thirds together stay under 60%. In 909 pop songs, one in fifty has more than four in five of its off-beat notes on thirds, on both of them.

Eighteen pop songs in threes, each played with fitting drums and without. Counted here are the notes that stand at their place in the bar, for the songs that this changes:

| Song | Written before | Now | Notes at their place |
| --- | --- | --- | --- |
| 693, with drums | 4/4, as swing | 12/8 | 66% to 100% |
| 741, with drums | 4/4, as swing | 12/8 | 52% to 100% |
| 801, with drums | 4/4, as swing | 12/8 | 55% to 99% |
| 092, no drums | 4/4 | 12/8 | 76% to 100% |
| 693, no drums | 2/4 | 6/8 | 17% to 100% |

In song 350 the bars start half a bar late, before as now, and the score says that beat 1 is not confirmed. Of the other 30 recordings, 19 were written in 6/8 already. The rest, all but one without drums, were written in 3/4; the [next section](#two-groups-of-three-in-a-bar) is about them.

A 12/8 bar may change chord on any of its four beats, like a bar of 4/4 (score schema 26; a bar of 6/8 on its two).
Without drums fewer notes land exactly on the thirds, and [another rule](free-bars.md#three-or-six) finds such songs.

### Fast triplets

Metal in 12/8 has up to about 140 beats a minute. Until `beat-grid-v78` it stayed in 4/4 above 120, and most of its triplets were rounded to eighths and sixteenths. From `beat-grid-v79` on it is written in 12/8 up to 145. Between 120 and 145 it is enough that 45% of the notes between the beats lie on thirds, when the drums divide the beat in three as well and the snare has a backbeat there. The less common third still needs its 10%, which keeps fast swing and shuffles in 4/4: they have at most 5% there.

Of 563 kept drafts in two or four, 307 are faster than 120, and only metal in triplets changes among them. Twelve such pieces from 118 to 136, drafted from the sound: 10 are written in 12/8, and in these 96 to 100% of the notes that were found have their place in the bar. Before, it was 56 to 91% in ten of these pieces that were drafted both ways. In two, too few notes lie on the rarer third, and they stay in 4/4.

## Two groups of three in a bar

A bar of 3/4 and one of 6/8 last equally long, and a tracker may follow the quarter notes of both. With drums, the kick and the snare tell them apart (step 0a). Without them, broken chords in 6/8 were often written in 3/4.

Once the bars are found, every eighth of the bar is counted over the whole song, once for all notes and once for the low ones up to E3 (`app/six_eight.py`, since `beat-grid-v19`). In 3/4 the notes gather on the first, third and fifth eighth, in 6/8 on the first and the fourth. Twelve weights turn the counts into a chance, and from 75% on the bars are written in 6/8. The second and third eighth are tried as the start of the bar as well, because a tracker can be an eighth late. Bars whose other eighths are nearly empty, as in dotted halves or a jazz waltz that pushes its second half, stay in 3/4. So does everything that the musician tapped or chose.

`scripts/fit_six_eight.py` fits the weights on 507 art songs of the OpenScore Lieder Corpus (CC0). On songs left out of the fit, it finds 75% of the 226 in 6/8 and takes 2.5% of the 281 in 3/4 for one, before the check for nearly empty eighths.

**Flowing music** plays every eighth, and then the counts say little. Since Cycle 267 the [trees for music in threes](free-bars.md#three-or-six) have the larger say: they are asked whether these eighths are six of 6/8 or six of 3/4, and they also hear where the harmony moves. The counts add a fifth of their weight. No new model was needed. Every song was judged by trees that had not seen it:

| Songs whose quarters were tracked, with bars of the right length | Counts alone | Together |
| --- | --- | --- |
| 114 in 6/8, written in 6/8 | 53 | 98 |
| 255 in 3/4, written in 6/8 | 1 | 4 |

The start of the bar is right in 78 of the 79 songs in 6/8 whose bars never slip. When the two metres are within a factor of two, a review note names the other one. 14 of the 20 songs that are still wrong have it.

Of 21 pop songs in threes without drums one changes, from 3/4 to 6/8. Its published notes do start more often on the fourth eighth than on beats 2 and 3. None of 287 drafts of pop songs in four changes.

Without drums this decision also overrules the older signs for 6/8 (step 0a).

Whole drafts of 18 pop songs in threes, when the counts came (`beat-grid-v19`):

| | Notes at their place | Bars right | Written in 3/4 |
| --- | --- | --- | --- |
| Without drums | 40 to 66 of 100 | 64 to 78 | 10 to 5 |
| With fitting drums | 86 to 89 | 90 to 91 | 1 to 0 |

No song gets worse. The three test songs in 3/4 with known notes stay in 3/4, and of 36 pieces with published sheets one changes: Schubert's *Der Lindenbaum* was written in 6/8 and is now in 3/4, as printed. Five of the songs without drums are still written in 3/4, because their other eighths are nearly as common as the first and the fourth.

## A tune alone

A beat tracker listens for attacks that come back evenly, and a voice or a violin alone gives it few. For a recording that is [one line](note-model.md#a-voice-or-instrument-alone) without drums the beat is therefore found from the notes (`app/tune_beats.py`, since `score-pipeline-v50`). In the melodies of 855 pop songs four notes in ten start on a beat, a third halfway between two, and more on the last quarter of a beat than on the first; how long it takes until the next note goes with that place. `app/models/tune-beats-v1.json` holds how common each pair is. The beats are the likeliest chain through the notes, and the tempo may drift. The tempo that the tracker heard, and a usual tempo of about 78, only lean the choice. A tempo that the musician sets decides it. Then the bars are found as in other music without drums.

On 24 pop tunes, each played alone by one of twelve instruments, the beat was fully right in 2 before and in 13 now, in 16 when half or twice the speed counts. The bars rose from 32 to 63 of 100. On 19 practice tunes in many metres and styles the bars rose from 44 to 56. A swung tune can still be counted wrong, and so can one whose notes mostly fall between the beats. In 6/8 and 12/8, once chosen, the beat still comes from the sound.

## Beats the musician taps

Where a player speeds up, slows down and waits, no tracker keeps the count. **Tap every beat** (Cycle 129, [`app/tapped_beats.py`](../app/tapped_beats.py)) opens a tap pad in the player. The first tap is beat 1 of a bar; then every beat is tapped to the end, through the rests too, with a finger, the mouse or the space bar. At half speed it is easier. *Back 5 seconds* and tapping on replaces the taps from there. Taps that are not saved stay while the page is open.

- **Where a beat lands.** The taps are moved back by their common delay (found by where they meet the most notes, up to 0.3 s), then each one goes to the strongest attack within 0.12 s. A tap that bounced is dropped. Hi-hats and cymbals count a fifth of a kick or snare there since `beat-grid-v67`, because they play between the beats as well. Of 231 made-up songs tapped by a program as unevenly as a hand, at least nine in ten bar lines are right in 189 (163 before) when the taps come 0.15 s late, as through wireless headphones, and in 136 (95) at 0.2 s. Since `beat-grid-v74` the first tap of every bar counts more than the others where more is struck on it, because chords, bass and kick mostly start there; that needs bars of the same number of taps and no chosen 7/8 or 5/8. In 100 made-up songs tapped with 20 ms of spread the delay is then right in 92 songs at 0.15 s (83 before), 84 (54) at 0.2 s and 62 (30) at 0.25 s. Without their drums it is right in 93 (76), 82 (44) and 60 (25). Up to 0.1 s it is right in 99 or more. Headphones with a cable are still safer.
- **Every tap is one beat**, however long the player waited. Only after four and a half usual beats without a tap are the beats between filled in evenly.
- **A forgotten tap.** Since `beat-grid-v65` one or two missing beats are filled in where the taps around are even (within a fifth of a beat), the gap is as long as two or three beats and something is struck within 0.05 s of every beat inside. A review note says where. Before, every bar after it was a beat off. In 116 made-up songs, tapped by a program as unevenly as a hand with one tap left out, at least nine in ten bar lines are right in 103 now and in none before. In 468 passages of classical scores whose tempo sways, with every beat tapped, nothing was filled in wrongly. With a wait of nearly a beat put into each, a beat was wrongly added in 25.
- **The bars** are counted from the first tap. The beats stay where they are; only where a smoothly moving tempo explains them all to within 10 ms are they put on that curve, which rids them of the last jitter. Bars of two beats are only looked for when drums keep the beat. The time signature is still detected unless you chose one. Since `beat-grid-v66` that includes 5/4 and 7/4 in songs with drums: of 456 made-up songs tapped by a program as unevenly as a hand, at least nine in ten bar lines are right in 451 now and were in 415. In 6/8 and 12/8 each tap is a dotted quarter.
- **After the last tap** the bars go on at the tempo of the last beats. A review note says so when more than eight seconds follow.
- Taps replace a set tempo and older choices about bar lines, and a tempo set later replaces the taps. Bar lines can still be moved, and shorter bars marked, afterwards.
- The score records `sources.tappedBeats` (how many and a digest), and the heard chords carry `+p` and the digest in their grid version. `PUT /api/jobs/{id}/score/tapped-beats` takes `{"beats": [seconds, ...]}`, or `null` to follow the recording again.

Measured through the whole app on 36 recordings with known scores, from the full mix (share of the true bar lines within 0.1 s; written rhythms that match the printed ones; chords by time):

| Recordings | Bar lines | with taps | Rhythms | with taps | Chords | with taps |
| --- | --- | --- | --- | --- | --- | --- |
| 12 piano performances (ASAP, only for testing) | 55% | 98% | 54% | 71% | | |
| 10 art songs, sampled instruments | 82% | 94% | 86% | 85% | | |
| 14 popular songs, sampled instruments | 98% | 99% | 96% | 96% | 96% | 97% |

The taps were simulated: every beat of the known performance, 20 ms late on average and uneven by 30 ms (standard deviation). With taps 40 ms late and 50 ms uneven, 94% of the piano bar lines start where they should. Wireless headphones that play 0.2 s late can still be too much for dense music; speakers or a cable are safer.

## Bar lines the musician sets

When kick and chords repeat every half bar, beat 1 can end up on beat 3, and the score says that the bar start is unconfirmed. Under **Bar lines** beside the draft score, the musician says on which beat the higher click of *Hear the count* falls instead of 1. Every bar line then moves on to the next beat 1, by one, two or three beats.

- The choice is saved as a moment in the recording: that many beats after a bar line in the middle of the score on screen. Drafting again starts a bar on the beat nearest to that moment, so the choice stays right when the tempo, the time signature or the beat grid changes.
- Asking again before drafting still counts from the bars on screen. "Detect again" removes the choice.
- In 6/8 and 12/8 the bars move by whole beats of three eighths: from 4 in 6/8, and from 4, 7 or 10 in 12/8 (since `beat-grid-v18`). Where a dotted quarter lies between two quarter beats of the grid, the grid is read half a beat further.
- A recording whose beat could not be followed has nothing to move bars to; setting a tempo helps there.
- The score records `sources.barLine` in seconds, and the heard chords carry it in their grid version, such as `+b12.500`.
- One choice holds for the whole recording, except where its [parts have different time signatures](#parts-with-different-time-signatures). When the bars are right on one side of a place only, the song has [a shorter bar](#a-single-shorter-bar) there.

## A single shorter bar

Many pop songs have one bar of 2/4 in the middle, often just before a chorus: about one in five of the POP909 songs whose two published sets of bar lines agree with each other and with the passages that repeat (66 of 310). Counted in fours, every bar after it is half a bar off. Under **A shorter bar** the musician gives the number of that bar, how many beats it has and on which side of it the bars are right, and drafts again. Since Cycle 334 the number need not be counted out: stop *Hear the count* in the first bar that sounds wrong, or in the first that sounds right, and press *The count goes wrong here* or *The count comes right here*. That fills in the bar before it, and the side.

- With the bars before it right, the short bar starts where that bar starts on screen, and the bars after it move. With the bars after it right, it ends where that bar ends on screen, and the bars before it move. Chords are heard again on the new bars.
- The side called right stays where it is, whatever the drums and chords suggest: bars are counted from the marked bar. In a song with several short bars, start with the first and draft again after each.
- The mark is a moment in the recording, like a bar line the musician sets, and goes along when all bar lines are moved. Every mark is listed with its bar and time and can be removed on its own.
- A bar may end in the middle of a beat: 3.5 beats is a bar of 7/8 beside 4/4, 2.5 one of 5/8 and 1.5 one of 3/8. Steady beat tracking runs on between the beats after such a bar. A tracker that follows the music loses the half there, or over the next few beats; the time up to four beats after the bar tells which it was, and the bar line is then counted from the start of the marked bar. On one made recording with an eighth cut out, the bar line came within 0.03 s of its place. PopEx does not look for these bars itself. The half beat takes eighths and sixteenths but no triplets. A score with such a bar cannot be read by a PopEx from before Cycle 373.
- In a song in 7/8 or 5/8 the setting is called **A longer or shorter bar**: a bar can have any other length in eighths, up to a quarter more than the others, such as one bar of 4/4 among those of 7/8 (`bars_around` in `app/odd_metres.py`). The score keeps the time signature that most bars have. Measured on 16 made-up songs in 7/8 with a marked bar of 3/8, 2/4, 5/8, 4/4 or 9/8 (160 drafts): in 15 songs every bar line on both sides is right; in the other one, one or two near its unevenly followed start are not. PopEx does not look for such bars itself.
- The first bar cannot be shortened; moving the bar lines does the same. Bars of 6/8 and 12/8 cannot be shortened either.
- Inside a score, bar `n` still starts at beat `n` times the beats of a bar. The last beats of a short bar are simply missing: nothing starts there, and no length counts them ([`app/short_bars.py`](../app/short_bars.py)). Only a short bar has a `beats` field (score schema 23).
- The score records the marks as `sources.shortBars`, and the heard chords carry them in their grid version, such as `+s1f0c…`.

**PopEx looks for bars of two beats itself** in songs in 4/4, with drums (`app/half_bars.py`) as follows, and [without drums](free-bars.md#half-a-bar) since Cycle 310 in a similar way:

- Every beat gets a chance of starting a bar from how the harmony, the bass and the held notes move there, with the same small model that finds the [bars of music without drums](free-bars.md#how-it-works). The bars are the likeliest path through the beats, four at a time. A bar of two is possible at a price, so it is written only when the music after it clearly speaks for the other bar lines.
- Such bars are listed as found in the recording, and a review note names them. The place can be a bar or two off. Removing one keeps the others, marking another adds it, and both turn the list into yours: nothing is searched then until you choose "Detect again". Moving the bar lines moves the found bars along.
- The same evidence chooses beat 1 where the drums and chord changes leave it open: beat 1 or 3 under a clear backbeat, any beat without one. The score still calls such a bar start unconfirmed.

On 110 whole songs from POP909, played with sampled instruments and transcribed by PopEx, the share of right bar lines (precision and recall combined, within 0.12 seconds):

| | `beat-grid-v11` | `beat-grid-v12` |
| --- | --- | --- |
| 66 songs with half bars inside | 74% (right throughout: 24 songs) | 86% (37 songs) |
| 44 songs without | 96% (43 songs) | 99% (44 songs) |

One of the 110 songs got worse. No song without a half bar was given one, and neither was any of 108 shorter test songs. The price of a bar of two was chosen on these songs; the model never saw them. A third of the half bars is found, most often the ones with much music after them.

**Since `beat-grid-v20` the drummer and the bass have a say** (`app/drummed_bars.py`, model `drummed-bars-v1`). Of the 880 songs of POP909 in 4/4, about a third have a bar of two beats, or of six, after which the chords go on changing on the new bar lines.

- Every beat is also described by the kicks, snares, other drums and bass notes on the sixteenths up to two beats around it, and by how much is struck just before and after it. A pattern that starts anew, often after a fill, shows the bar line.
- The trees learned from made-up drummers, who are clearer than real ones. So the judgement of the notes alone keeps a say of its own. How much each counts was chosen on 103 songs.
- With both, two more things are clear enough to be written: a bar of three beats, and a single beat after a whole bar. A singer who holds a note does that, and so does a beat tracker that loses a beat or counts one twice. Since `beat-grid-v44` that takes half as much evidence again as before. Where a drummer enters late, swing often sounded like such a bar: in 17 swing pieces whose drums enter in bar 9, 93% of the bar lines are now right, 88 before. In 44 pieces with one real bar of three beats and 45 with one of two, nothing got worse, nor in 23 other pieces with a late drummer, where nothing changed.
- A shorter bar needs at least five bars of music on both sides. The likeliest path also says which beat starts the bars of the whole song.

Right bar lines in whole drafts from the full mix:

| Songs | `beat-grid-v19` | `beat-grid-v20` |
| --- | --- | --- |
| 14 passages with a half bar inside | 78% | 89% |
| 16 famous pop songs | 82% | 85% |
| 24 pop songs with a moving bass | 91% | 92% |
| 18 songs in 6/8 and 12/8 with drums | 90% | 96% |
| 20 whole songs with odd bars (recall and precision) | 90% | 91% |
| 20 whole songs without (the same) | 94% | 99% |

Four more sets with 64 songs did not change. In the famous songs two of four with an odd bar are now right throughout; one whose tempo is not heard rightly lost what it had. About half of the half bars are found, some of them a bar or two off. A kick on every beat still leaves the half bar open.

**What did not help** (Cycle 333), measured on 42 passages with a half bar and 186 drafts without, more than half of them with real drummers. Eight of the 186 are given a short bar that is not there. A higher price for a bar of two takes most of those away, but their bars stay wrong, because beats 1 and 3 look alike in them all along; and it loses real ones. From a price of 9 to one of 17, the 186 drafts gain nothing on average and the 42 lose 3 points. A say for `groove-bars-v2` in stretches of 32 to 64 beats does the same.

**Since `beat-grid-v36` the trees know drummers who play freely** (`drummed-bars-v2`). Until then every drummer they had met repeated a few bars evenly, so soft strokes, other bars and long fills could pass for a new start. Now half of them play as people do, as for [beat 1](#bars-under-a-real-groove). The trees count more than before (1.0 instead of 0.6), the notes alone less (0.5 instead of 0.7), and a shorter bar costs more (12 instead of 9).

| Bar lines right, passages of 90 seconds | `drummed-bars-v1` | `drummed-bars-v2` |
| --- | --- | --- |
| 41 songs with real drummers | 94.4% | 95.8% |
| the same with a singer | 94.8% | 96.1% |
| the same with made-up drum parts | 95.9% | 96.6% |
| 42 passages around a half bar, real drummers | 81.5% | 82.9% |
| the same with made-up drum parts | 88.8% | 90.6% |

With even bars the gain comes from two songs that got a half bar or a wrong beat 1 before. The two shares and the price were chosen on these recordings. 35 of the 42 songs with a half bar are among those both models learned from; trees that never saw them do as well (82.9% and 90.5%). In 600 made-up songs with whole bars, where two or four chords go round and a free drummer plays, 39 get a short bar that is not there (47 before). What is left is mostly the place: a half bar is often found one to six bars too early or too late.

Trees that judge directly whether a bar has only two beats, from the signs at its start, its middle and its end, did not place it better: over the five sets the bar lines gain 0.3 points at best, for 150 KB more.

Checked on whole songs from POP909 with one to three such bars, played with sampled instruments and marked one after the other as a musician would: over six songs, bar lines within 0.12 seconds of the published ones rose from 76% to 99% (precision and recall combined; the lowest from 59% to 100%).

## What a score records

Score documents have this since schema 6. `timing.beatGrid` is `null` when too few beats were tracked (the score then uses one constant tempo and warns about it), or:

| Field | Meaning |
| --- | --- |
| `version` | `beat-grid-v39` (`beat-grid-v38` before a beat that glides onto the sixteenth beside it was put back, `beat-grid-v37` before swing and running sixteenths were written at the played speed, `beat-grid-v36` before the hits could say the tempo where the tracked beats fit none of them, `beat-grid-v35` before the trees for short bars had met drummers who play freely, `beat-grid-v34` before beats between the tracked beats were looked for stretch by stretch and near ties of beats and eighths were written slow, `beat-grid-v33` before the trees for bars with drums had met lively drummers, `beat-grid-v32` before a beat that slides in the middle of a song was put in line, `beat-grid-v31` before whole songs were asked stretch by stretch whether their beats are eighths, `beat-grid-v30` before half bars were found without drums, `beat-grid-v29` before flowing 6/8 whose quarters were tracked was told from 3/4 by the trees, `beat-grid-v28` before a song without drums whose dotted quarters were tracked could be written in 6/8, `beat-grid-v27` before 6/8 without drums was told from 3/4 by trees, `beat-grid-v26` before beats without drums were followed on the notes, `beat-grid-v25` before the trees for quarters and eighths had heard songs, `beat-grid-v24` before slow songs without drums were asked whether they are in two or in four, `beat-grid-v23` before the notes alone could tell quarters from eighths, `beat-grid-v22` before beats between the tracked beats were found, `beat-grid-v21` before stumbling beats were followed at another tempo, `beat-grid-v20` before steady drums could mend a slipping beat, `beat-grid-v19` before the drums helped to find shorter bars, `beat-grid-v18` before the notes alone could tell 6/8 from 3/4, `beat-grid-v17` before bars of 6/8 and 12/8 could be moved, `beat-grid-v16` before beats that divide in three were written in 12/8, `beat-grid-v15` before the notes could set the beats per bar where the drums leave them open, `beat-grid-v14` before silence at the start stopped getting a bar, `beat-grid-v13` before the whole groove decided the bars, `beat-grid-v12` before all bars moved with a bar line the musician set, `beat-grid-v11` before bars of two beats were looked for, `beat-grid-v10` before a beat followed between the notes was moved onto them, in music without drums; `beat-grid-v9` before the bars of music without drums could follow a lost beat; `beat-grid-v8` before the notes could set the metre of music without drums; `beat-grid-v7` before the harmony alone could tell beat 1 from beat 3; `beat-grid-v6` before a moving tempo was followed with a curve; `beat-grid-v5` before a tempo the drums contradict was followed again; `beat-grid-v4` before beats counted twice as fast were halved; `beat-grid-v3` before harmony changes helped find beat 1; `beat-grid-v2` before 6/8 was recognised; `beat-grid-v1` before beats per bar came from the drums and bass) |
| `mode` | `steady` or `following` |
| `barPhaseSource` | `drums`, `harmony`, `drums-and-harmony` (both from schema 18), `analysis`, `musician` (from schema 20), or `none` |
| `barPhaseConfidence` | 0 to 1, or `null` when the source is `none` |
| `onsetShiftSeconds` | how far detected onsets moved the grid |
| `trackedBeats` | beats the analysis supplied |
| `firstBeatSeconds` | time of beat 1 of bar 1; negative when a pickup bar begins before the recording |

`timing.tempoBpm` is the grid's tempo. Each measure's `startSeconds` and `endSeconds` are the real times of its bar lines, so bars may differ in length. Note and hit `startSeconds`/`rawTimeSeconds` are the detected times and are never changed; `startBeat`/`rawBeat` are positions on the grid and can be slightly negative for sound just before bar 1.

Scores built by `score-pipeline-v5` or earlier stay readable and downloadable and are flagged for rebuild.

## Warnings a musician sees

- the tempo moves and bars follow the tracked beats;
- beat 1 could not be confirmed and bars start on the first tracked beat;
- beat 1 comes from the audio analysis alone;
- too few beats were tracked, so bars use one constant tempo;
- the song is silent for a while, and the count after it should be checked;
- the beat was first followed at a tempo where the snare never repeats, and which tempo the bars follow instead.

## Which counts to check first

Two things about a draft go together with bar lines that are clearly off (fewer than 90% in place): nothing confirmed beat 1, and the tempo moves. Counted in 136 drafts of ordinary pop songs, with synthesizers and real drummers, and in 42 passages chosen because a half bar is in them (Cycle 340):

| Draft | Ordinary songs | Around a half bar |
| --- | --- | --- |
| Beat 1 unconfirmed and the tempo moves | 8 of 31 off | 8 of 15 off |
| All others | 3 of 105 off | 5 of 27 off |

So the card says **Check the count first** on drafts with both, and plays the count with one press. The notation page says it too, above the music: **Hear the count** plays the recording with clicks from the first bar shown, and then asks what you count where the higher click falls. Any other number than 1 moves the bar lines, drafts the song again and shows it, in about half a minute for a whole song. **Something else is wrong** opens the other choices about the count. It goes when the musician has set something about the count, corrected something, marked a bar as checked or pressed **The count is right**, which the browser remembers for this draft. It asks for a look at about one ordinary draft in four and finds 8 of the 11 with bar lines clearly off. Some songs are in more than one of the sets.

That the beat was first counted twice as fast says nothing of the kind: the tempo is wrong in 3 of 110 drafts with that note and in 4 of 68 without it. It stands with the other notes about the song.

## Limits

- Bars are only as good as the beat tracking. Half-tempo or double-tempo tracking that the drums do not settle, gives wrong bars; set the tempo to correct it. A lost beat is made good in music without drums only.
- A song at 144 with a half-time beat sounds the same as one at 72 with a backbeat. The usual length of a bar tips the scale; set the tempo if you count it the other way.
- Whether a bar of two slow beats or four fast ones is written cannot be heard for certain: a 2/4 song may be drafted in 4/4 until you choose 2/4, and a fast song with nothing between its beats may be drafted at half its tempo. Tempo rubato, as in solo piano pieces, still puts about a third of the bar lines in the wrong place until you [tap every beat](#beats-the-musician-taps).
- Only 3 and 4 beats per bar are inferred, [5 and 7](#bars-of-five-and-seven) only with drums, and 6/8 only from a three-beat result: without drums from a root-and-fifth bass at the quarter-note pulse, or from bars of six eighths in threes; when the bars could be half of a 6/8 bar, a note says so. 9/8 is not recognised, and 5/4, 7/4, 5/8 and 7/8 without drums only when you choose them. Without drums, about one in four songs in 6/8 that are tracked in quarter notes is still written in 3/4. A 6/8 bar gets one chord symbol; the half-bar chord change at the second dotted quarter is not written.
- PopEx looks for a change of time signature inside a song only where the song has [drums](#parts-with-different-time-signatures). Elsewhere you [set it yourself](#a-change-of-time-signature-set-by-hand).
- MIDI export carries one tempo, so it plays in notated time rather than following the recording.
