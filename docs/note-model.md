# Note detection with Basic Pitch

When a recording has separated stems, PopEx detects the notes on the vocal, bass and accompaniment stems with **Basic Pitch** (`basic-pitch-icassp2022-v1`), a small neural network from Spotify that hears several notes at once. The full mix, used when stems are not available, still uses the pYIN pitch tracker.

## Why

pYIN follows one pitch at a time. On the first real recording measured with the [accuracy scoreboard](accuracy-scoreboard.md) it found a bass note in only a third of the bars and turned every accompaniment chord into a single note. With Basic Pitch on the same stems:

| Indicator (same recording, same reference chords) | pYIN | Basic Pitch |
| --- | --- | --- |
| Bass notes per bar | 0.54 | 2.02 |
| Bars with any bass note | 33.7% | 71.3% |
| Bass notes on the reference chord root | 59.7% | 76.9% |
| Vocal notes flagged low confidence | 50.8% | 30.9% |
| Vocal notes inside the key | 89.0% | 92.6% |
| Accompaniment | one note at a time | chords kept |

These are indicators, not note accuracy: the reference for that recording has chords but no notes. They show the bass line now follows the harmony and the accompaniment keeps its chords.

## How it runs

- The model file is bundled (`app/models/basic_pitch/nmp.onnx`, 230 KB) and checked against its SHA-256 before use. It runs on the CPU with ONNX Runtime. Nothing is downloaded.
- Audio is read at 22,050 Hz and processed in overlapping two-second windows, exactly as in Basic Pitch 0.4.0. The decoding of notes from the model output is a port of Basic Pitch's own code and was checked to reproduce its note events exactly on a real stem.
- Per stem:

  | Stem | Range | Shortest note | Result |
  | --- | --- | --- | --- |
  | Bass | 30 to 400 Hz | 80 ms | one line |
  | Vocals | 80 to 1200 Hz | 100 ms | one line |
  | Accompaniment | 60 to 2100 Hz | 80 ms | chords kept; up to 12000 notes, the strongest |

- **Starts on the attack** (from `stem-notes-onset-v7`). The model often reports a start up to 150 ms late or early, most of all for low notes. For every note, stem or mix, the start moves to the moment its own first six harmonics rise the most, looked for from 150 ms before to 80 ms after the reported start and preferring nearer moments. From there it goes back to where that rise begins (from `stem-notes-onset-v35`, [below](#notes-that-begin-softly)). A start without a clear rise stays. Two notes of one pitch on the same attack (within 50 ms) become one, and a repeated pitch ends where it is struck again.
- **Held notes stay whole** (from `stem-notes-onset-v8`). Vibrato and a swelling voice break one long note into several of the same pitch. A note that follows one of its own pitch within 120 ms continues it, unless the model's onset activation within 90 ms of its start reaches a limit: 0.65 for sung lines (the vocal stem, and the melody of a recording without accompaniment), 0.55 for the bass stem and the accompaniment stem. For the lowest line of a mix, see the next point, and for its melody [below](#a-tune-that-repeats-its-notes). In the mix's chords line (from `stem-notes-onset-v12`) and the accompaniment stem (from `stem-notes-onset-v13`), [another rule](struck-notes.md) says which notes go on, unless there are too few to compare. On test songs with known notes, real repeats of a sung pitch reach 0.74 or more in 99 of 100 cases, and most breaks inside a held note stay under 0.65.
- **A repeated bass note is written as often as it is struck** (`bass-strikes-v3`, [`app/bass_strikes.py`](../app/bass_strikes.py), from `stem-notes-onset-v16`). In a full mix a bass that repeats a note was often written as one long note: that was 12 to 16% of the bass notes of 32 pop songs. The model's own attack signal cannot tell a strike from a kick during a held note; at a level that finds most repeats, it finds four false ones for each. So every conceivable moment inside a held note is weighed by 51 signs: how four groups of the note's own harmonics rise and dip there (a chord note an octave higher only sounds on the even ones), whether such a chord note starts there, what happens between them, in the lows and in the highs, what the model heard, and how long the note has lasted. A second look adds whether the bass is struck at the same place a beat, half a bar and a bar away. A strike is written from a chance of 80% on. The decision trees come from `scripts/train_bass_strikes.py`: songs of POP909 (MIT) with a made-up bass in sixteen patterns, from one note per bar to sixteenths, and art songs, [mixed in several ways](#a-bass-in-the-studio).

  Bass line of the full mix, F1 in percent, on songs left out of the training (the 80% was chosen on these songs; 70 to 90% differ by about a point):

  | Songs | Before | Now |
  | --- | --- | --- |
  | 16 famous pop songs | 87 | 89 |
  | 16 more well-known pop songs | 85 | 90 |
  | 17 graded songs | 72 | 76 |
  | 7 check songs | 68 | 70 |
  | 14 popular standards | 81 | 86 |

  Of the 70 songs 59 gain, up to 20 points, and 7 lose, up to 6. Separated bass stems keep the simple rule: 95% of their notes are right, and the same method gained nothing there.
- **One line** for vocals and bass. Since `stem-notes-onset-v30` the vocals are [their likeliest line](melody-line.md#the-melody-of-a-voice-stem), and this rule serves the bass, and a voice with too few notes to compare. A note that still rings when the next begins, as with legato singing or reverb, does not compete with it: both stay, and the earlier one ends where the next begins. The later note counts as the next one when it starts at least 60 ms after the earlier one and outlasts it at three quarters of its strength or more, or is stronger and starts at least 30% into it, or shares at most a quarter of the shorter one. Any other two overlapping notes compete, and the stronger is kept. Up to `stem-notes-onset-v5`, every overlap of more than 30 ms dropped the weaker note, which lost about half of a sung melody.
- Without separated stems, the model hears the full mix once (30 to 2100 Hz, shortest note 80 ms) and its notes are split into three estimated lines, each labelled as a line of the mix, never as a stem:

  | Line | Taken from | Rule |
  | --- | --- | --- |
  | Lowest line (`mix_bass`) | notes at or below E3 | [the likeliest bass](#the-bass-of-a-mix); the lowest where too few notes are heard to tell |
  | Melody (`mix_melody`) | remaining notes at or above G2 | [the likeliest tune](melody-line.md); the highest where too few notes are heard to tell |
  | Chords (`mix_chords`) | every other note | held notes stay whole; [overtones and echoes](struck-notes.md) are marked and left out of the score, not of the transcription |

  Both single lines ignore notes shorter than 100 ms and weak notes that start at least 20 ms inside a note more than 1.67 times as strong (usually its overtone or undertone); those stay in the chords line. So does a note struck together with another one, exactly 12, 19, 24, 28 or 31 semitones above it (its second to sixth harmonic) and under three quarters of its strength. Two notes clash only when they overlap by more than a quarter of the shorter one; a smaller legato overlap keeps both, and the earlier note ends where the next begins. The score writes the melody as **Melody (from the full mix, draft)**, the lowest line as the default **bass tablature** line (standard staff plus TAB; on the **Bass line** staff if bass TAB is switched off), and the chords line in the **Accompaniment reduction** on a grand staff. The key-finding step uses the lowest line as its bass evidence.

  On the synthetic test song (melody, bass, chords and drums mixed, with known notes) this found the melody with recall 0.98 and precision 0.86 and the bass with recall 0.70 and precision 0.68. pYIN on the same mix had written 30 notes that followed the bass and no melody.
- **Leaks are left out** (from `stem-notes-onset-v9`). Where an instrument rests, a separated stem still holds the others faintly, and the model hears them as clearly as real notes. A note is a leak when, in the 120 ms after its start, its stem is more than 15 dB below its own usual level (the level it reaches in its loudest twentieth) and another pitched stem is more than 12 dB louder. A quiet passage that the instrument plays alone stays. Any note more than 40 dB below the usual level of its stem, or of the full mix, is left out too, such as noise after the music. The transcription says how many notes were left out. On 44 test songs with known notes and simulated stems (16 of them well-known pop songs) this removed 749 of 1253 false vocal notes and 313 of 492 false bass notes, and one real note in all.
- **Notes far below the voice are marked** (from `stem-notes-onset-v14`). Up to three notes in a row of the vocal stem that lie 14 semitones or more below the median of the six notes on either side are probably the bass or an undertone. They stay in the transcription, marked, and out of the score, and the review notes count them. In 60 test songs from simulated stems 65 notes lay that low: 64 were not sung. A longer low passage stays, because it may be another singer; a leap of a ninth or more down to a single note is lost.
- Each note's confidence is the model's average activation over the note. Notes under 0.45 carry a weak-activation warning.
- **Faint overtones stay out of the notation.** In the full mix's chords line, a note from C6 up with a confidence under 0.40, above the melody and one to three octaves (or an octave or two and a fifth, or two octaves and a third) over a sounding note, is probably an overtone, if it was not [marked](struck-notes.md) before. The accompaniment reduction leaves it out, unless the song has as many strong notes (0.50 or more) that high. The score data and MIDI keep it, and the review notes count such notes. On 36 pieces with published sheets the rule left out 48 notes, none of them printed; on 44 other songs 200 notes, 2 of them played. The rule is applied when the notation is written, so saved scores profit at once.
- If ONNX Runtime or the model is unavailable, or the model fails on a stem or the full mix, that source uses pYIN and the transcription says so.

## A mix is heard twice

A snare or a cymbal covers the moment at which a note begins. The note model then hears the note but not its start, so the note is joined to the one before, starts late, or is taken for an echo. In 40 songs with real drummers that was the lot of 18% of the melody notes, while only 6.5% were not heard at all.

Since `stem-notes-onset-v52` a full mix therefore goes through the note model twice ([`app/second_view.py`](../app/second_view.py)): as it is, and after everything short and noisy was taken out. A note is a line in the spectrum and a hit is a column, so the median over 0.7 seconds in time against the median over 330 Hz in pitch says how much of each place belongs to a note (Fitzgerald, 2010). Both views are averaged; for the start of a note the surer one counts half, because a drum can only hide a start from one of them. The trees for played notes, tune, bass and bass strikes were learned again on what is heard now. What was taken out is only used here: nothing is played or stored without its drums, and the drums are heard in the whole mix.

F1 of the notes in 63 songs of 90 seconds, finished as in a studio, `stem-notes-onset-v51` and `v52`:

| | Melody | Bass | Accompaniment |
| --- | --- | --- | --- |
| 21 with real drummers | 67.8 → 69.0 | 76.7 → 78.2 | 61.8 → 62.1 |
| 21 with programmed drums | 72.1 → 73.3 | 75.7 → 77.7 | 63.7 → 65.2 |
| 21 with real drummers and a made-up singer | 78.9 → 78.8 | 76.2 → 77.5 | 63.9 → 65.0 |

Whole drafts of 40 songs in each set, in percent:

| | Real drummers | Programmed drums | Real drummers, sung |
| --- | --- | --- | --- |
| Tempo | 97.5 → 100.0 | 100.0 | 97.5 |
| Bars | 94.6 → 95.5 | 97.5 | 95.0 |
| Key | 100.0 → 97.5 | 100.0 | 97.5 |
| Chords | 91.0 → 91.7 | 92.7 → 92.6 | 91.0 → 91.4 |
| Melody right | 82.7 | 83.7 → 85.7 | 89.3 → 89.6 |
| Melody found | 62.0 → 62.7 | 66.1 → 66.4 | 66.4 → 66.9 |
| Bass right | 84.2 → 85.5 | 82.0 → 83.3 | 84.0 → 84.9 |
| Bass found | 72.8 → 73.9 | 72.2 → 74.2 | 73.3 → 73.9 |
| Accompaniment right | 63.8 → 62.9 | 66.7 → 66.1 | 63.3 → 62.7 |
| Accompaniment found | 52.5 → 54.3 | 53.4 → 55.7 | 52.6 → 54.1 |
| Rhythm | 98.2 → 98.1 | 98.5 | 98.4 → 98.5 |
| Drums right | 88.0 | 88.9 | 84.4 |
| Drums found | 73.2 | 86.0 | 72.1 |

The accompaniment pays for the notes it finds with a little precision. The one key signature that is lost is a passage without B flat or B, which F major and C major explain equally well.

A stem is heard once, as before, and so is a voice or an instrument alone, which no drum hides: on 36 tunes and basses alone the second view would have cost 1.2 points of F1 in the sung ones and 1.4 in the basses. A minute of a mix takes about two seconds of one core longer.

## Notes that begin softly

A voice, a choir or a string often sounds softly at first, waits for some 50 ms, and then swells. It rises the most in the swell, and up to `stem-notes-onset-v34` its note started there: 50 to 120 ms late. Since `stem-notes-onset-v35` the start goes back from the steepest moment. PopEx looks for the softest moment of the note's harmonics in the 150 ms before it and for the loudest in the 60 ms after it. The note starts at the last moment at which less than 30% of the way between them is done. A plucked or struck note has no such beginning, and moves by a few milliseconds. A note that follows one of its own pitch within 120 ms stays at the steepest moment: it is struck again, or a held note wavers.

Notes that start within 50 ms (30 ms) of where they were played, in percent of all notes played. The songs are 40 of POP909 in the two mixes of [What to expect](what-to-expect.md). The 30%, the 150 ms and the 60 ms were chosen on 40 of these 80 recordings, and the table shows the other 40. Values around them do as well.

| | All parts equally loud: before | after | Tune in front: before | after |
| --- | --- | --- | --- | --- |
| Melody | 67 (59) | 72 (66) | 77 (66) | 83 (75) |
| Accompaniment | 83 (82) | 84 (82) | 77 (75) | 78 (76) |
| Bass | 95 (86) | 96 (87) | 96 (84) | 96 (85) |

In whole drafts of all 40 songs more of the melody is found, 60 instead of 55% with all parts equally loud and 80 instead of 76% with the tune in front, and a little more of what is written is right. In the first mix 33 songs find more of their melody and 6 less, the worst of them by 4.4 points. Tempo, bar lines, key and drums come out the same.

## A tune that repeats its notes

A tune often sings two syllables on one pitch. Up to `stem-notes-onset-v43` the melody of a mix joined such repeats unless the model heard the attack at 0.65 or more. That limit keeps vibrato from breaking held notes, but it also joined notes that are plainly struck again. Since `stem-notes-onset-v44` the tune is treated as the bass is: every conceivable moment inside a held note is weighed by the same 51 signs and by whether the tune starts a note at the same place a beat, half a bar and a bar away (`tune-strikes-v1`, [`app/tune_strikes.py`](../app/tune_strikes.py)). The windows are half as long, for a tune lies higher and moves faster. A repeat is written from a chance of 60% on; 40 to 70% do about as well. It works in both directions: a break that is less likely is joined, however clearly the model reported it.

The trees come from `scripts/train_tune_strikes.py`: 629 renderings of songs of POP909 (MIT) and art songs (CC0), two in five with a made-up singer. The 40 songs of [What to expect](what-to-expect.md) are not among them:

| Melody | All parts equally loud | Tune in front | Finished as in a studio |
| --- | --- | --- | --- |
| Right | 88.3 → 88.9% | 92.4 → 93.7% | 84.1 → 83.9% |
| Found | 66.7 → 68.3% | 82.4 → 83.5% | 60.5 → 61.7% |
| Songs that find more, and less | 25, 2 | 17, 6 | 19, 2 |

Nothing else in the drafts changes but the place of a few notes in the bar. A person who sings over six made-up bands, as loud as the voice or 6 or 12 dB softer, comes out the same: 793 notes instead of 790 in 18 mixes, and one right note less. So held and wavering notes stay whole; what a real voice gains by it is not known.

Notes that are still written as one long note are mostly those of an artificial choir that sings on without a consonant or a rest, where there is hardly anything to hear.

## The bass of a mix

Until `stem-notes-onset-v25` the bass line was the lowest note at every moment. A tom or the undertone of a chord can sound lower, and notes that were short or an octave above another one were not looked at. Now the bass is found the way [the tune](melody-line.md) is (`bass-line-v2`, [`app/bass_line.py`](../app/bass_line.py)): every note up to E3 that lasts 60 ms gets a chance from its loudness, length, attack and tone, from what sounds with it, and from how it fits the low notes around it. The likeliest chain of single notes is the bass.

The strikes of a repeated note (above) are then only added to this line. Before, all repeats were joined first, and only those with a chance of 80% were separated again. On the pop songs below that lost 4 to 6 points. A repeat that the line already has now stays from a chance of 40% on (20% up to `stem-notes-onset-v39`). Below that it is mostly a kick drum that broke a held note in two.

`scripts/train_bass_line.py` makes the trees from songs of POP909 (MIT), with made-up bass lines in sixteen patterns, and from art songs of the OpenScore Lieder Corpus (CC0), where the lowest notes of the piano are the bass. The songs below are left out.

Bass line in whole drafts from the full mix, F1 in percent, a note counted within 50 ms. In brackets, how many of the written notes are right and how many of the played ones are found:

| Songs | `stem-notes-onset-v25` | `stem-notes-onset-v26` |
| --- | --- | --- |
| 16 famous pop songs | 81 (85, 77) | 94 (96, 91) |
| 16 more well-known pop songs | 81 (84, 77) | 94 (97, 92) |
| 7 check songs | 66 (59, 77) | 88 (90, 86) |
| 24 pop songs | 83 (87, 80) | 96 (98, 94) |
| 16 more pop songs | 86 (88, 83) | 97 (98, 95) |
| 24 pop songs with a moving bass | 83 (87, 79) | 95 (98, 92) |
| 17 graded pieces | 73 (76, 70) | 88 (95, 83) |

Of the 120 lines 119 get better, by up to 32 points, and none gets worse. Bars, chord symbols, melody and drums come out nearly the same, and the key signature of two songs changes where two were almost equally likely. The bass of these songs is played by sampled instruments. In four real recordings, whose notes are not known, leaps of more than an octave went from 42 to none, and fewer notes are written.

### A bass in the studio

A compressor turns the whole song down at every kick and lets it come up again, so a held bass swells as if it were struck again. Rooms and tone controls blur its attacks. In songs finished that way (`scripts/studio.py`) one bass note in five was a repeat that nobody played. Both models had only heard plain synthesizer sound, with the drums far behind. Since `stem-notes-onset-v40` they learn from 623 songs: 180 pop songs as the synthesizer plays them, 178 with all parts about equally loud, 177 finished as in a studio, and 88 art songs.

Bass line in whole drafts of 40 pop songs left out of the training:

| | Finished as in a studio | All parts equally loud | Drums far behind |
| --- | --- | --- | --- |
| Right | 70.9 → 81.7% | 90.8 → 92.8% | 95.5 → 96.5% |
| Found | 73.9 → 71.5% | 87.3 → 88.3% | 93.7 → 93.7% |

### A bass in another style

The trees know the basses of pop and art songs and are unsure of others: in swing, fusion and guitar music a quarter to a third of the bass notes were heard and then left to the chords. Since `stem-notes-onset-v59` the [chance that a note is played at all](struck-notes.md) counts beside theirs, 0.8 times in log odds. The left hand of a piano is surely played too, so nothing is added while a note that the trees are sure of is held. On the notes heard in 41 to 63 seconds of each piece, finished as in a studio, a note counted within 70 ms:

| | Bass found | Written notes right |
| --- | --- | --- |
| 18 made-up swing pieces | 67 → 77% | 78 → 84% |
| 10 made-up fusion pieces | 47 → 58% | 79 → 84% |
| 16 made-up guitar pieces | 48 → 53% | 74 → 71% |
| 8 made-up rock pieces | 61 → 63% | 90 → 90% |
| 10 made-up metal pieces | 26 → 24% | 62 → 64% |
| 27 pop songs | 74 → 79% | 73 → 75% |

The weight was set on the same pieces, so new music may gain less. All are played by sampled instruments.

### A bass is known by its pattern

Those trees judge a low note by its sound and by the notes next to it. In soul, bossa nova, disco and samba 9 to 26% of the bass notes were heard and still left to the chords. Since `stem-notes-onset-v66` a third look ([`app/bass_again.py`](../app/bass_again.py), `bass-again-v1`) also compares bars. It finds after how long the bass comes again, and asks of every note whether one stands at the same place one or two rounds earlier and later, and whether it is the same pitch. So a note under a kick drum can be known from its place, and an echo by standing at none. The bass may now take [notes that were heard softly](#notes-that-begin-softly) too, as the melody may.

`scripts/train_bass_again.py` makes its trees from 619 pieces: songs of POP909 (MIT) with made-up bass lines, and made-up pieces in many styles (`scripts/measure_styles.py`, `scripts/more_styles.py`). The pieces measured here were not among them, but most of their styles were.

Whole drafts of 41 made-up pieces and of one minute of 12 pop songs, a note counted as `scripts/measure_pop_songs.py` does:

| | Bass found | Written bass notes right |
| --- | --- | --- |
| 15 in bossa nova, disco and samba | 57 → 71% | 84 → 88% |
| 3 in metal and slow 12/8 | 50 → 48% | 70 → 84% |
| 6 in styles the trees have never heard, such as trap, polka and jazz waltz | 91 → 91% | 91 → 92% |
| 17 in other styles | 77 → 83% | 86 → 90% |
| 12 pop songs finished as in a studio | 82 → 85% | 83 → 90% |
| The same 12, all parts about equally loud | 95 → 96% | 90 → 96% |

Of the 41 basses 23 get clearly better and none clearly worse; of the 12 pop songs three lose 1 to 3 points finished as in a studio, and one loses 4 with equally loud parts. With a whole style left out of the training, the bass notes of that style still gained about 4 points of F1. Melody and bar lines stay as they were. Chord symbols of the 41 pieces are right for 72% of the time instead of 74%, mostly in the same three styles: where the new bass is wrong in a few places, the chord takes its root from it. In the pop songs they stay at 95%.

Later looks talk each other out of a bass of which little is heard. So the first look counts as much as the last. All pieces are played by sampled instruments; how much a real recording gains is not known.

### The lowest string of a five-string bass

The note model hardly hears notes below E1. It hears their overtones, so the bass was written an octave too high, or not at all: in a mix the low B of a five-string bass was right in 32 of 252 places. Rock in drop C and much modern pop and gospel lie there.

Since `stem-notes-onset-v46` the notes B0 to Eb1 are looked for by themselves (`deep-bass-v1`, [`app/deep_bass.py`](../app/deep_bass.py)), in the full mix and in a bass stem. Wherever overtones of such a note begin together, the spectrum is read at its first twelve harmonics and between them. The note an octave above has no odd harmonics, and a guitar that plays fifths above has no fundamental, fifth or seventh. The rise of the harmonics tells a new attack from a note that rings on. A second look knows how sure the same note is elsewhere in the song. A note is written from a chance of 80% on, if the line has at least three deep notes, and what the line had there moves to the chords.

Since `stem-notes-onset-v48` the note model must also have heard at least one deep note of the line by itself. In mixes finished as in a studio, some notes of a bass with four strings, most often D2, sounded to the trees as if they were an octave lower. In songs with a real deep bass the note model misses most deep notes, but seldom all. In 988 renderings, 507 of them with a usual bass, notes nobody played were added to 8 of the 507 before and to 1 now; of the played deep notes 67% are found instead of 69%, and 90% of the written ones are right, as before. Training the trees again with a singer and more usual basses did not help: 7 songs instead of 8.

`scripts/train_deep_bass.py` makes the trees from 471 renderings of songs of POP909 (MIT) with made-up bass lines, some of which go down to B0, C1, Db1 or D1. In a third of the mixes a guitar plays the bass line an octave above. Notes below E1, judged by trees that had not seen the song:

| | Found | Of the written ones right |
| --- | --- | --- |
| Drums far behind | 60 → 76% | 93 → 93% |
| All parts equally loud | 47 → 69% | 90 → 90% |
| Finished as in a studio | 43 → 59% | 87 → 86% |
| Bass alone | 53 → 73% | 90 → 93% |

Songs whose bass stays above come out the same to within 0.2 points. All of these basses are played by sampled instruments: no real recording of a five-string bass with known notes was at hand.

### A bass hidden by guitars

In metal the guitars often play the line of the bass an octave above it, and the note model hears only them. Since `stem-notes-onset-v60` the trees for deep notes look from E1 to E2 as well (`hidden-bass-v1`), if the song hides its bass: places where a low note is likelier than not, the note model did not hear it and the bass line has nothing or only an overtone must be at least 0.3 times as many as the notes of the line. In 13 of 14 made-up metal pieces they are 0.36 to 1.7 times as many, in 27 pop songs 0.25 at most. Then a note is written from a chance of 35% on, and what the line had there moves to the chords.

Bass line of the full mix, 41 to 63 seconds of each piece, finished as in a studio, within 70 ms:

| | Bass found | Written notes right | Pieces that change |
| --- | --- | --- | --- |
| 14 made-up metal pieces | 30 → 59% | 68 → 87% | 13 |
| 8 made-up rock pieces | 70 → 73% | 86 → 85% | 1 |
| 27 pop songs, 18 swing, 10 fusion and 10 guitar pieces | as before | as before | none |

The limits were set on all of these pieces but four of metal, which gain as much. The pieces are made up and played by sampled instruments, so a real band may come out differently.

### Where no bass plays yet

Many songs begin with a piano or guitar alone. The likeliest line of low notes then is its left hand, and up to `stem-notes-onset-v63` the bass part was full of notes that a bass player does not play.

Since `stem-notes-onset-v64` such notes go to the accompaniment (`app/bass_rests.py`). This takes two signs together: the drums are silent for at least six seconds, and nine in ten of the low notes there lie at least five semitones above the middle of the bass elsewhere in the song. It holds before the band enters, in a break and after the end. A bass that plays alone as low as later stays, and so does a high bass solo over drums. Songs without drums and a bass stem stay as they were.

Bass and drums were left out of the first bars, 8 as a rule, of songs finished as in a studio:

| | Written bass notes right | Bass found | Accompaniment found |
| --- | --- | --- | --- |
| 16 pieces at hand while this was built | 73 → 77% | 62 → 62% | 37 → 38% |
| 19 other pieces, 14 of them pop | 65 → 73% | 75 → 75% | 49 → 51% |

In 241 drafts of songs whose bass plays throughout, 115 of them with drums that rest, no note moves. A metal guitar that begins as low as the bass is not told apart, nor is a left hand that goes as deep. A bass that really plays a high line alone, without drums, for six seconds or more is moved to the accompaniment; its notes can be given back to the bass by hand. All pieces are played by sampled instruments.

## Recordings beside standard tuning

Tape speed, a guitar tuned by ear or an upload that was sped up move every note of a recording by the same part of a semitone. The model listens at the pitches of A = 440 Hz, so it heard such recordings badly. Since `stem-notes-onset-v18` the tuning is measured first ([`app/recording_tuning.py`](../app/recording_tuning.py)): every spectral peak of the whole recording votes with its place between two semitones, taken around a circle and weighted by the square root of its loudness. From 8 cents on, the audio is resampled to standard pitch before the model hears it, and the times of the notes are turned back into those of the recording. Stems take the tuning of the whole recording, and the [chord recogniser](audio-chords.md) (since `audio-chords-v9`) puts its semitones in the same place.

- **How well it is measured.** On 137 recordings with a known or presumed tuning it is off by 1.2 cents on average, 3 at the 95th percentile and 7 at most. Drums, noise and silence do not agree on a tuning, and then standard tuning is assumed.
- **What it changes.** Four pop arrangements, sped up or slowed down, scored from 0 to 100:

| Cents beside A = 440 Hz | Melody | Bass | Accompaniment | Chords |
| --- | --- | --- | --- | --- |
| 0 | 83 | 88 | 74 | 97 |
| +35, before | 78 | 78 | 52 | 94 |
| +35, now | 86 | 88 | 74 | 96 |
| -35, before | 88 | 86 | 28 | 93 |
| -35, now | 86 | 87 | 74 | 95 |
| 50, before | 45 | 46 | 9 | 36 |
| 50, now | 85 | 89 | 74 | 97 |

- **Halfway between two semitones** both names are equally right. Notes, chords and key agree on one of them, which may be a semitone from the published key.
- **Playing along.** From 15 cents on, the review notes say how far to retune. The [written notes](hear-the-score.md) sound in the tuning of the recording, so the two can be compared.
- A tuning that drifts within a recording is not followed.

## Quiet recordings

A recording whose loudest moment lies more than 20 dB below full scale, as from a phone across a room, is raised to a usual level before the model hears it (since `stem-notes-onset-v19`). The model itself does not mind, but what tells a repeated bass note from a held one is measured on absolute loudness: at -30 dB the bass line of four pop arrangements fell from 86 to 70 of 100, at -40 dB to 47. Now it stays at 86 or 87. Stems are left as they are, since a nearly silent one holds only what leaked into it.

## A voice or instrument alone

A tune that is hummed, sung or played alone is no mix, but its notes ring into each other, and splitting them into melody, lowest line and chords put four in ten into an accompaniment that nobody played. Since `stem-notes-onset-v23` a recording without separated stems is written as one line when, without echoes and overtones, two notes sound together at most 45% of the time and three at most 5.5% (`app/single_line.py`). On 24 tunes alone these shares reached 32% and 3%; the nearest of 105 other recordings had 29% and 8%.

A dense, produced recording can look the same when little of it is heard: of 40 pop songs finished as in a studio, three were written as one melody or bass, without any chords. What gives a band away is how far its notes reach. Between the lowest and the highest twentieth, 66 voices, instruments and basses alone span 24 semitones at most, and those three bands 38 to 59. Since `stem-notes-onset-v38` a recording that spans more than 30 is one line only when two notes sound together at most 15% of the time.

Each note then lasts until the next begins. What is probably an echo, an overtone or a held note going on starts no note of its own; it stays in the raw result, marked, and the score leaves it out. An overtone does not sound without its note, so a note is never less likely played than an overtone that starts with it. A line whose middle note lies below E3 and that goes below E2 is written as a bass, with tablature. A man who sings alone has as low a middle note but seldom goes below E2; 178 bass lines all go down to A1 or lower. Until `stem-notes-onset-v34` such a voice was written as a bass. No chord symbols are written: the ones heard in a tune alone were right a quarter of the time. On 12 tunes on six instruments that were not used for setting the limits, the line rose from 73 to 89 of 100, with nothing beside it.

[Its beat comes from its notes](beat-grid.md#a-tune-alone), and two bars in three are right. When they are not, change the count, tap along or set the tempo.

## Both sides of a stereo recording

The model hears one channel. Adding left and right weakens what the two sides hold in opposite phase, as pianos and guitars before two microphones, a chorus or a reverb do. Since `stem-notes-onset-v22` each patch of about 30 Hz and a fifth of a second is looked at by itself, and one side is turned where they work against each other (`app/both_sides.py`). In ordinary songs this turns less than a tenth of one side. More than a quarter means an instrument that is wide as a whole, up to synthesizers made of two opposite sides; turned, it would drown bass, drums and voice, so such a recording is added as it is. On 40 pop arrangements the accompaniment rose from 64 to 68 of 100, and by 1 from separated stems; voice and bass stayed within a point. Drums and chords still listen to the plain sum.

## Applause around the music

A live recording starts and ends with its audience, and applause heard as music became bars of cymbals, stray notes and chord names. Since `stem-notes-onset-v21` the two ends of the recording are searched for it, half a second at a time from the outside in, until music is heard. Averaged over a second the spectrum of applause is smooth: its highest points stand 2 to 5 dB above their neighbours, those of music 8 to 28 dB. Drums alone have few peaks too; their kick, and the gaps between their hits, tell them apart. About three seconds of an audience count, and what lies outside the music is left out of the notes and drum hits. The review says so ("The first 13 seconds and the last 20 seconds hold applause or background noise and no music, so nothing was written there.").

Real applause (test clips only, not shipped) was laid before, after and partly over 32 pop arrangements: 29 were found at both ends, and no note of any song was lost. The other three hold one person clapping slowly. Among 500 recordings without an audience none was cut; the one live orchestra recording in the set was, at its applause. Bars that start before the first note are not written, so the applause gets none.

## Limits

- Applause in the middle of a song, one person clapping, and an announcer who speaks before the music are not left out.

- Basic Pitch was trained on solo and small-ensemble recordings and synthesised multitracks. Separated pop stems contain bleed and artefacts, so expect extra or missing notes, especially in the accompaniment.
- A backing vocal louder than the lead can win.
- Drums are not transcribed by this model.
- The full-mix lines are estimates. The melody can hold notes of a harmony part or an instrument that plays between the phrases; the lowest line can pick up low chord notes or a ghost note below the bass; instruments are not identified. Separated stems give better lines when they are available.

## Licence

Code and weights: Apache License 2.0, Copyright 2022 Spotify AB. The licence and NOTICE ship next to the model. See [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) for training-data provenance.
