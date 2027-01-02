# Chords heard in the audio

PopEx names chord symbols by listening to the recording (`audio-chords-v22`, [`app/audio_chords.py`](../app/audio_chords.py)), not only from the notes its pitch tracker found.

## Why

The first harmony pass names a chord from the transcribed notes inside a time window. A single-line pitch tracker finds few of the notes of a chord, so most of a real recording stayed without a symbol. On the first real recording measured with the [accuracy scoreboard](accuracy-scoreboard.md), chord symbols appeared on 2 of 162 bars and the root was right for 1.5% of the reference chord time. Listening to the audio puts a symbol on 148 of 160 bars with the root right for 87.9% of that time.

## How it works

1. **Beats.** The same [beat grid](beat-grid.md) the score uses supplies the beat times. If too few beats were tracked, beats come from the analysis tempo.
2. **Sound.** Two sources are used when available:
   - the separated accompaniment and bass stems, which are free of drums and voice;
   - the harmonic part of the full mix.

   Where the stems are loud enough they decide; where they fall quiet (a verse carried by voice and drums) the full mix takes over. Without separated stems the full mix is used throughout.
3. **Profile per beat.** Each beat gets a pitch-class profile for the chord tones and one for the bass register.
4. **Compare.** Each beat is compared with major, minor and (from `audio-chords-v8`) diminished triads on all twelve roots and with "no chord". A diminished chord is rare, so it has to be heard a little more clearly than its neighbours; a dominant seventh, which holds one, is told apart by its bass. The bass supports the root, and at half that weight the chord's fifth. Without the fifth, a bass line moving between root and fifth (D on beat 1, A on beat 3 under a D chord) read as a change to A on beat 3: a loud bass note's overtones (octave, fifth and major third) look like a major chord built on that note. A real change still wins, because the chord tones above the bass change with it. Triads inside the song's scale get a small preference, which settles major against minor where the third is weak. A song that moves to another key for good (a last chorus a semitone up) has one scale for each part (from `audio-chords-v7`); the parts are found from the transcribed notes, bar by bar, in the same way as the [key signatures of the score](../app/key_changes.py).
   **The transcribed notes are a second witness** (from `audio-chords-v6`). For each beat, how long every pitch class sounds in the notes is compared with the same triads, with a quarter more weight than the sound. Overtones struck together with their note are left out, and the melody counts a fifth, because it often leaves the chord. With the notes there, the preference for the scale is half of what it is without them, since they hold most thirds themselves (from `audio-chords-v8`; before, the notes counted as much as the sound, bass notes half, and the scale in full). This settles major against minor where the third is faint or the key pulls the other way (D7 in G minor read as Dm).
   **Learned chances** (from `audio-chords-v10`, [`app/chord_chances.py`](../app/chord_chances.py)). Where there are notes, the comparison above is only one voice of two. The other is a small network that was trained on songs with known chords. From the root of each possible chord it looks at the beat and the ones before and after it: what sounds in the middle and in the bass, and which notes are heard in the accompaniment, the melody and the bass line. It knows a chord over another bass from the notes above it. The same numbers serve all twelve roots, so it prefers no key. Since `audio-chords-v13` a note counts by its [chance of having been played](struck-notes.md), and the network also knows bands and finished recordings. More under [Bands and finished recordings](#bands-and-finished-recordings).
5. **No chord.** A stretch that is silent, or mostly percussive over about two bars (a drum-only intro), is "no chord".
6. **One path.** A single path through the beats is chosen that prefers to change chord on bar lines, then on half bars. In 6/8 the bar's three quarter-note beats are split into six eighths, so the half bar falls on the second dotted quarter (the fourth eighth), where 6/8 songs change chord; each eighth weighs half a beat, so the split does not make changes cheaper. A segment's `beats` then counts eighths.
   A change elsewhere in the bar costs a little more than one on the half bar (3.0 against 2.5; 1.5 on the bar line), so a chord heard clearly for one beat is not always smoothed away. With the learned chances these prices are 0.8, 2.2 and 2.8 in log odds, and a change also gains or loses by how usual the step is, from the annotated chords of 718 songs: after C most often F, then D, Dm and Am.
7. **One-beat chords.** A chord that lasts one beat pays for two changes, and when it shares notes with its neighbours (C and G share G) the path still smooths it away. So after the path is chosen, a beat takes another chord when all of these hold:
   - it is heard mostly from the separated stems;
   - its own evidence prefers that chord by at least 0.45;
   - the bass is on that chord's root.

   The full mix is not trusted this far, because a sung melody moves on every beat. On synthetic bars with pushes on beat 4 and one chord per beat, 9 of 12 bars are exact from the stems (6 before) and 10 of 12 from the full mix (6 before). A walking bass under one chord per bar (root, second, third, fifth) still adds no change.
8. **Confidence.** Each segment carries a confidence: with notes the chance of its root, averaged over its beats, and without them how clearly its chord beat the best rival root. On 124 test songs this chance is honest: of the beats shown with 90% or more, 98% have the right root, of those with 80 to 90% it is 86%, and of those with 50 to 60% it is 63%. A segment whose root is below 0.4 is left unnamed. What a score shows since `audio-chords-v12` is the chance of the whole chord, its third included. More under [Doubtful chords](#doubtful-chords).
9. **Sevenths** (from `audio-chords-v11`, [`app/chord_sevenths.py`](../app/chord_sevenths.py)). For every major and minor chord two questions are asked: does it carry a minor seventh, and, for a major one, a major seventh? Small decision trees answer from twenty-five signs, all seen from the root of the chord: how much of the seventh the accompaniment plays beside the triad and beside other tones, on how many of its beats, how often it is struck, what sounds there, what the bass has, how common the tone is in the song, and whether it comes with the next chord. Probable echoes do not count, soft notes do, and neither does a tone that only the melody sings.
   A chord that comes back mostly keeps its colour. So every chord is judged twice, the second time knowing how likely the seventh was where the same chord stands elsewhere. From a chance of 0.4 on, it is written `7`, `maj7` or `m7`. Without transcribed notes the older rule for clear sound in the stems is still used. More under [Which chords have a seventh](#which-chords-have-a-seventh).

Recognition is deterministic and runs locally with the libraries PopEx already uses. No model is downloaded.

A recording that lies 8 cents or more beside standard tuning is heard on its own semitones, the same as for the [notes](note-model.md#recordings-beside-standard-tuning).

## Power chords

A root and a fifth without a third, as distorted guitars play them, is written as such: `C5`, in MusicXML a chord of the kind `power`. Up to `audio-chords-v13` it became major or minor, whichever the scale or an overtone suggested. [`app/power_chords.py`](../app/power_chords.py) reads it from the transcribed notes of the accompaniment and the melody, without probable overtones:

- all chords on the same root are judged together. Their thirds may sound for at most a tenth of the time of their roots and fifths, and the fifth has to be there;
- the song needs such chords on at least two roots. One chord without a third in a pop song keeps the name it had;
- at least half of the three chords before and after one have to be without a third too, so that a chorus of full chords stays one.

Measured on pieces that were [made up for the purpose](what-to-expect.md#other-styles): of 309 power chords in 12 rock and metal pieces 268 are found, and 2 of the other chords there are taken for one. None was found in 47 pop songs and 12 pieces of jazz, fusion and piano. The limits were chosen on a third of these and hold on the rest. The triads on the same root are offered beside the chord when it is doubtful. Without transcribed notes no power chords are written.

## Over a walking bass

A jazz pianist who plays with a bass leaves the root to it: Dm9 is F, A, C and E over a walking D. The reader above learned from pop, where the root is doubled, and wrote Fmaj7. Since `audio-chords-v15` a song whose bass walks is read by [`app/walking_chords.py`](../app/walking_chords.py):

- the third and the seventh name the chord and count most, root and fifth less. Ninths and thirteenths are allowed above it and not written;
- the root is where the bass stands on the first beat of a bar, and a little less so on the third. On the other beats the bass walks over notes of the chord, which say little;
- `maj7`, `7`, `m7`, `m7b5` and the plain major and minor chord are told apart, and a seventh has to be heard to be written (`audio-chords-v16`). A new chord is cheap on the first beat, dearer in the middle of a bar and rare elsewhere.

In half a bar where the pianist rests, the next chord is in the bass alone, such as the G7 in Dm7, G7, Cmaj7. Until `audio-chords-v20` the chord before was written on. Since `audio-chords-v21` the changes that jazz makes most cost less: from a minor chord to the dominant a fifth below it, from a dominant to any chord a fifth below it, and a little less to other chords a fifth below. A bass that only passes such a note over one long chord gains less, as nothing leads on from there. Only songs whose bass walks are read so; the chords of all others stay as they were, to the last digit.

On 12 made-up swing pieces the chords went from 66 to 76% right on average. On 11 more, made afterwards and read both ways from the same notes, the roots went from 78 to 87%, and none got worse. The chances stay honest: where they say 83% on average, 92% are right. Tunes that stay on one chord while the bass walks through the scale lose a little: 72 to 68% of the roots in a made-up extreme case, where the piano plays once in a bar.

A plain chord shares all its notes with the seventh chord a third below it: C is Am7 without its A. Until `audio-chords-v21` such a chord was often taken for the other one, because all of its notes fit. But a walking bass plays the root of every chord. Since `audio-chords-v22` a root that is hardly heard in the whole bar, neither in the bass nor above it, counts against its chords there. Read both ways from the same notes, the right root is on this share of the beats:

| Made-up pieces | Before | After |
| --- | --- | --- |
| 11 in ska | 87% | 99% |
| 9 in country | 77% | 98% |
| 3 in polka | 62% | 79% |
| 38 in swing, 22 other jazz pieces and 53 slow blues | 86 to 96% | the same within a point |
| 3 in ska and 3 in country, made afterwards | 84 and 92% | 100 and 98% |

A bass walks when at least half of the beats start with a bass note, at least 82% of these notes differ from the one before, and at least 70% of all bass notes start on a beat. None of 34 pop songs and 30 rock, fusion, metal and guitar pieces does.

In house music and dance pop the bass waits for the kick and plays between the beats. Up to `audio-chords-v17` such a bass was not asked at all, and Dm9 over a D between the beats became Fmaj7. Since `audio-chords-v18` a bass with at least 70% of its notes halfway through a beat counts for the beat it is in. In ten made-up pieces with such a bass, made after the rule, the right major or minor chord stands for 83% of the time, and for 52% before. Four of them have their bar lines in the wrong place, and there nothing changed. Of about 450 drafts of other styles only a few have such a bass, and the five that were drafted again kept their chords.

## Songs full of sevenths

More kinds of song are read in this way, the first two since `audio-chords-v16`:

- **Most chords have a seventh**, by the [trees for sevenths](#which-chords-have-a-seventh), for at least 55% of the time, as in fusion. All chords are then read as over a walking bass. In pop it is 40% at most.
- **The sevenths are in the tune**, as in music for one guitar. The trees do not count what only the tune plays, since a singer leaves the chord often. Where this reading has the same roots for at least 85% of the time and a seventh for at least 55%, its sevenths are taken. Roots and thirds stay. Where the chords sound for less than half as long as the tune, the tune counts in full here, and a quarter elsewhere (`audio-chords-v17`).
- **The roots are missing** (since `audio-chords-v19`), as often in hip-hop, bossa nova and ballads. Without its root Dm9 sounds like A minor above F, and Bbmaj9 like F: a fifth too high. So both readings are compared. Where they agree for 35% of the time or more, differ elsewhere, and the plain one is a fifth higher for at least half of the rest, this reading is taken. It has to find sevenths for 80% of the time, and to be sure of itself (60% on average) unless they differ by a fifth for 70% of the rest. In pop and rock the readings differ by a third instead, between C and Am7, and there the plain one is right.

The last rule was set on 638 kept drafts, where it changes 12 songs and makes all of them better. In 16 pieces made afterwards (hip-hop, bossa nova, ballads) the right major or minor chord stands for 81% of the time, 73% before. Five of them got better, by 8 to 37 points, and none worse.

It still missed most of hip-hop, where this reading finds fewer sevenths and is less sure. Since `audio-chords-v20` less is enough when the accompaniment plays sevenths to the chords of the plain reading too: the plain one is a fifth higher for at least 40% of the rest, this one finds sevenths for 60% of the time, and the two agree for 25%. A seventh counts as played by how long it sounds against the longest note of the accompaniment in each chord. In hip-hop that is 19% and more on average. A pop song whose chords go up a fifth in every bar, from C to G, fits all the rest, but has 5% there; 12% are asked for.

In 7 hip-hop pieces that were read wrongly, the right major or minor chord stands for 82% of the time now and for 50% before. The rule was set on these. In 8 pieces made afterwards it is 51 → 87% and 59 → 100% in two, and the same in the others. None of 63 pop songs changes, 14 of which were drafted after the rule was set, nor does any of 32 rock, metal and fusion pieces. One of 10 guitar pieces does, and as much of it is right as before.

Time with the right chord in [made-up pieces](what-to-expect.md#other-styles) and pop songs, on the same transcribed notes before and after:

| | Pieces | Root | Whole symbol |
| --- | --- | --- | --- |
| Swing | 18 | 54 → 79% | 39 → 74% |
| Fusion | 10 | 87 → 92% | 70 → 90% |
| Fast clean guitar | 10 | 99 → 98% | 21 → 75% |
| Pop | 34 | 95 → 95% | 72 → 73%, two songs better and none worse |
| Rock and metal | 16 | as before | as before |

The weights were set by hand on some of these pieces. On six pieces each that were made afterwards the symbol is right 87% of the time in fusion and 69% in guitar music. The made-up bass has the root on the first beat always, as textbooks teach it; a player who leaves it out there will get more wrong chords.

## Bands and finished recordings

Up to `audio-chords-v12` the network had only heard songs whose tune stands in front of a soft band, and it took every note by the confidence of the note model, which is high for many echoes too. Since `chord-chances-v2` it learns from 900 passages of 40 beats: 300 with the tune in front, 300 with all parts [equally loud](struck-notes.md#as-loud-as-in-a-band), and 300 [finished as in a studio](struck-notes.md#as-in-a-studio). Where the published chord says major and only the minor third is played, or the other way round, what is played counts.

On 40 passages of each kind from songs left out of the training, beats with the right chord:

| | Tune in front | Equally loud | Finished |
| --- | --- | --- | --- |
| `chord-chances-v1`, notes by confidence | 91.0% | 90.2% | 88.1% |
| `chord-chances-v1`, notes by their chance | 91.4% | 90.8% | 89.7% |
| `chord-chances-v2`, notes by confidence | 91.5% | 90.5% | 88.9% |
| `chord-chances-v2`, notes by their chance | 91.9% | 91.9% | 90.6% |

A network of twice the size, other weights for the notes and other prices for a change gave nothing more than chance would.

In whole drafts of 40 songs less is left of it, because their shapes and the rules after the path already corrected some of these beats. The time with the right chord grows from 92.6 to 93.1% (soft drums), from 92.5 to 92.8% (equally loud) and from 90.1 to 90.6% (finished). Single songs lose up to 10 points or gain up to 16. In finished songs 7.4% of the written chords are wrong instead of 8.5%, and 14% instead of 18% are marked as doubtful. The chances stay honest: of the chords with 90% or more, 99% are right.

## Doubtful chords

A chord whose chance is below 0.75 is **doubtful**: it carries a question mark in the piano roll, and the panel below offers what it could be instead (`app/doubtful_chords.py`, since `score-pipeline-v58`). On 60 songs from a full mix, where 7% of 1602 chords are wrong:

| Marked by | Marked | Of the marked ones wrong | Of the wrong ones marked |
| --- | --- | --- | --- |
| the chance of the root, as shown before | 10% | 34% | 49% |
| the chance of the whole chord | 10% | 43% | 62% |

The commonest mistake is major for minor on the right root or the other way round, which the chance of the root cannot see. With every chord the three next likely ones are kept (`others`). For a wrong chord that is doubtful, the right one is the first of them in 53% and among the three in 82% of the cases.

In whole drafts of 40 of these songs 98 of 1291 written chords are marked. 40 of them are wrong, which is 47% of all wrong ones, and for 36 of these the right chord is offered.

A bar is settled by choosing one of the others, by writing its chords, or by *It is right* (*They are right* where it has several). A chord named only from the notes, without the sound, has no such chance and is not marked.

## The bass after a slash

The listener names the chord. Its bass is added when the score is built (`app/slash_chords.py`, since `score-pipeline-v49`), from the bass line written in the same bar, so symbol and staff always agree: a C over a bass that starts on E and stays there for at least 0.6 of its time becomes `C/E`. Only the third, the fifth and a seventh of the chord count (`C/E`, `C/G`, `C/Bb`, `C/B`, `Am/C`, `Am/E`, `Am/G`); a bass that starts on the root and moves on, or plays root and fifth in turn, changes nothing. Key, sections and capo shapes are told by the chord as before.

In 909 pop songs with annotated chords, 7% of the chord time has such a bass. 24 songs with many of them were rendered to audio. Chord and bass were both right 62% of the time before; now 67% from the full mix and 69% from separated stems (on the half of the songs kept back until the rule was fixed, 61 to 70 and 63 to 72). Where the chord is right its bass is right all but one time in fifty. On 40 songs whose bass keeps to the roots, a right chord gets a wrong bass 0.1% of the time; where a wrong chord gets one there, it is nearly always the root of the true chord.

With such a bass the chord itself is harder to hear: C/E holds two of the three notes of E minor, and PopEx still names more than half of them wrong, mostly after their bass note: about 41% have the right chord, 36% up to `audio-chords-v9`.

## Which chords have a seventh

Until `audio-chords-v10` thresholds decided, set on synthetic tones. In songs with annotated chords they did no better than never writing a seventh: from a full mix they found 8% of those on major and 44% of those on minor chords, and half to five sixths of what they wrote was wrong.

`app/models/chord-sevenths-v1.json` holds the trees as plain numbers. `scripts/train_chord_sevenths.py` makes them from 640 clips of POP909 (MIT), played by FluidSynth with a made-up bass and drums, half of them also as separated stems. No song, note or sound is part of PopEx, and the songs it is tested on are left out. In cross-validation, the time with exactly the right chord where the triad is right:

| | Sevenths named | Of the named ones right | Time exactly right | Without naming any |
| --- | --- | --- | --- | --- |
| full mix | 56% | 62% | 93.3% | 91.4% |
| stems | 58% | 64% | 93.8% | 91.8% |

Whole drafts of other songs, where root and third are right:

| Songs | From | Sevenths named | Of the named ones right | Time exactly right |
| --- | --- | --- | --- | --- |
| 16 famous pop songs | full mix | 42 → 53% | 58 → 49% | 95.2 → 94.5% |
| 24 pop songs | full mix | 41 → 35% | 61 → 98% | 91.7 → 93.6% |
| 24 pop songs with many chords over other basses | full mix | 27 → 36% | 64 → 64% | 86.7 → 87.2% |
| 20 pieces from easy to hard | full mix | 29 → 47% | 88 → 98% | 76.0 → 82.6% |
| 16 famous pop songs | stems | 66 → 53% | 64 → 69% | 96.0 → 96.1% |
| 16 more famous pop songs | stems | 41 → 29% | 49 → 57% | 89.0 → 89.9% |
| 24 pop songs with many chords over other basses | stems | 44 → 63% | 65 → 79% | 88.0 → 91.9% |
| 20 pieces from easy to hard | stems | 70 → 76% | 95 → 99% | 89.2 → 91.4% |

The annotations of these songs are themselves partly made by a program, and where a pianist touches a seventh for a moment two people would write different symbols.

## Accuracy

How much of the time the chord symbol of a finished draft names the right chord (root and major, minor or diminished), in songs whose chords are known, played with sampled instruments:

| Songs | From | `audio-chords-v9` | `audio-chords-v10` |
| --- | --- | --- | --- |
| 16 famous pop songs | full mix | 78% | 82% |
| 9 of them | stems | 80% | 81% |
| 16 more famous pop songs | full mix | 81% | 84% |
| 24 pop songs | full mix | 90% | 92% |
| 16 pop songs | full mix | 87% | 87% |
| 24 pop songs with many chords over other basses | full mix | 69% | 72% |
| the same 24 | stems | 70% | 72% |
| 20 pieces from easy to hard | full mix | 92% | 93% |
| the same 20 | stems | 92% | 92% |
| 18 songs in 6/8 and 12/8 | full mix | 85% | 87% |
| 8 short made-up songs | full mix | 92% | 88% |

The last row is a loss: in very plain songs a minor chord is now sometimes written as major, or a chord as its relative minor. Sampled instruments are easier than real recordings, so expect less from those.

`scripts/train_chord_chances.py` trains the network (12,000 numbers, 92 KB, run with NumPy) on 640 songs of POP909 (MIT), 42 seconds each, played with random instruments and a made-up bass that plays the bass note of each annotated chord. The songs below are left out.

## What was tried and did not help

Most songs play their verse and chorus more than once, so the chord of a beat could be heard in all of them together. Tried on 41 whole pop songs with 95.0% of their beats right:

- The evidence of all repeats averaged: 94.1%. A verse that comes again often has a chord changed on purpose.
- Repeats asked only where a beat is unsure of itself: 95.4 to 95.5%, but on another 30 songs only 0.1 to 0.2 points.
- The habit of the song (a D that is major everywhere else is probably major here): no gain at any weight, on 62 songs.

Of the beats with the right root and the other third, more than half are no mistake of the ear: the band plays the third that PopEx wrote, or none.

## What is deliberately not claimed

- Only major, minor, diminished, `7`, `maj7`, `m7`, or no chord. Suspensions, added notes and extensions, diminished sevenths, half-diminished and augmented chords are not named. Suspended chords were tried: the strictest rule on the heard notes named a tenth of them and was wrong two times in five.
- About half of the sevenths are named. One that sounds in only part of a long chord is left out and the triad is written, and so is any that only the melody sings.
- A chord in a passage without accompaniment is implied by the voice and whatever else sounds. It is usually right and less certain; its confidence is lower.
- The scale preference can pull a borrowed chord toward a chord inside the scale.

## Where it runs and what is saved

Recognition is the last step of the harmony stage. It is best effort: if the audio or a tempo is unavailable, or anything fails, nothing is saved, the harmony stage still completes, and the score uses chords named from transcribed notes as before.

The result is saved beside the job as `chords/audio-chords.<id>.json` (`popex-audio-chords`, schema 1), tied to the harmony result it was made with. The two newest results are kept, so a harmony run that is replaced keeps its chords until the new one is confirmed.

| Field | Meaning |
| --- | --- |
| `source` | `stems+mix`, `stems`, or `mix` |
| `scaleTonic` | tonic of the major-scale pitch set that holds the most energy |
| `segments[].startSeconds`, `endSeconds`, `beats` | where the segment sits |
| `segments[].symbol` | `C`, `Am`, `G7`, `Cmaj7`, `Am7`, …, or `null` |
| `segments[].confidence` | 0.4 to 1 for a named chord, otherwise `null` |
| `segments[].noChord` | `true` for a silent or drum-only stretch |
| `segments[].stemShare` | how much of the decision came from the separated stems (0 to 1) |

## In the score

When a saved result matches the job's current harmony run and analysis, the score maps its segments onto bars by time. A bar shows a symbol when one chord covers at least half of it and no other covers a quarter, as before; a bar split evenly between two chords shows none. The chord layer note says the symbols were heard in the audio and from which source. Re-run **Harmonize**, then rebuild the score, to add them to an existing recording.

## Measured

Share of the time with the right root, and with the right type (major, minor or diminished) on it, on songs with known chords played by sampled instruments. The weights of `audio-chords-v8` were searched on half of the songs of each kind. These are the other 50 songs, which only decided between the eight best sets of weights. `audio-chords-v7` is in brackets.

| Songs | Root, full mix | Type, full mix | Root, stems | Type, stems |
| --- | --- | --- | --- | --- |
| 14 songs composed for tests (graded and check songs) | 93.1% (93.7%) | 91.0% (91.5%) | 95.4% (95.6%) | 94.4% (94.1%) |
| 8 popular standards | 89.0% (87.7%) | 86.7% (84.7%) | 90.1% (89.0%) | 88.2% (87.3%) |
| 8 famous pop songs | 90.0% (89.0%) | 86.1% (84.5%) | 92.9% (92.1%) | 91.3% (89.8%) |
| 20 whole pop songs | 99.2% (98.7%) | 94.6% (92.1%) | | |

The 40 whole songs hold 104 seconds of diminished chords; 49 of them are named, and no other chord there is taken for one. The other 60 songs hold none, and 11 seconds of the two hours heard, once from the full mix and once from stems, are named so wrongly. Suspended chords are left out of the columns for the type.

Earlier versions were measured on other mixtures of these songs, so the numbers below cannot be compared with those above.

On 28 synthetic songs with known chords (20 graded by difficulty and 8 separate check songs), `audio-chords-v6` names root and quality right for this share of the time, against `audio-chords-v5`:

| Songs | Full mix | Separated stems (simulated) |
| --- | --- | --- |
| Graded | 91.7% (83.6%) | 94.5% (87.6%) |
| Check | 91.5% (87.2%) | 93.8% (89.4%) |

It names 58% of the graded songs' sevenths from stems and 28% from the full mix (none before), and writes a wrong seventh for 1 to 3% of the time. (The figures of today are [above](#which-chords-have-a-seventh).)

Of 110 whole songs of the POP909 collection, played by a synthesizer, 17 move to another key for good. With one scale for each part, `audio-chords-v7` names this share of their chords right, against one scale for the whole song (`audio-chords-v6`):

| Beats | One scale for each part | One scale for the song |
| --- | --- | --- |
| Before the change | 93.9% | 92.3% |
| After the change | 90.3% | 84.5% |

The chords of the other 93 songs do not change (93.0% right).

## Limits

- Tuned and measured on one real recording plus synthetic progressions. More recordings are needed before the 87.9% figure can be read as typical.
- A bar shows one chord, two at its halves, or one per beat; changes between beats are not shown. A one-beat chord whose root is the next chord's fifth (a lone C on beat 1 before F) is still absorbed, because the bass on a chord's fifth supports that chord.
- Wrong beats or bar lines move the chord changes with them.

## Older results

Results saved as `audio-chords-v1` named only major and minor chords; `audio-chords-v2` read a bass moving to the chord's fifth as a chord change; `audio-chords-v3` could change chord in 6/8 only on a quarter-note beat, so a change on the second dotted quarter was heard one eighth early or late, or not at all; `audio-chords-v4` smoothed away most chords that last one beat; `audio-chords-v5` did not use the transcribed notes; `audio-chords-v6` preferred one scale for the whole song; `audio-chords-v7` knew no diminished chords and trusted the scale more and the transcribed notes less. All stay readable. A 6/8 score built before `score-pipeline-v20` is marked out of date with the reason `compound-chords`; the time signature of scores saved before it was recorded is read from their score files once, when PopEx starts. Drafting a recording again re-hears its chords. A score with chord symbols built before sevenths (`score-pipeline-v11` or older) is marked out of date with the reason `seventh-chords`, and one built by `score-pipeline-v12` with the reason `bass-fifth`.
