# The melody of a full mix

Without separated stems, PopEx hears every note of the recording together. `melody-line-v8` (`app/melody_line.py`) picks the notes that are the tune. Until `stem-notes-onset-v10` the melody was simply the highest note, which works for a lead sheet and fails for a song with piano, where the accompaniment often plays above the voice.

## How it works

1. **Candidates.** Notes at or above G2 that last at least 60 ms and are not in the lowest line (at or above G3 until `melody-line-v7`, see [below](#a-low-voice)). Up to `melody-line-v2` they had to last 100 ms, and what might be an overtone of a stronger note was left out, which also lost tunes an octave or two above their accompaniment. With fewer than 24 of them there is too little to compare, and the highest note is kept as before, as it is when nothing sounds like a tune.
2. **Each note by itself.** Seventeen signs describe it: its loudness against the song's usual note and against what sounds with it, its length, how many notes sound above it and for how long, the distance to the next note above and below, how many notes start with it, how sharply it is struck (a voice or a violin starts softer than a piano), its place in the song's register, and doubled octaves.
3. **The tone of each note** (from `melody-line-v2`, [`app/note_tones.py`](../app/note_tones.py)). Thirteen measurements from the spectrum where the note sounds: the levels of its first eight harmonics, how far it has faded by the third quarter and by the end, where it is loudest, how much its pitch wavers and how far it lies from the note.
4. **Each note among its neighbours.** Small decision trees give every note a chance of being the tune. More signs then say how the note fits the notes that already look like the tune: the distance from their register, the size of the step to the next ones, the likeliest note it clashes with, and how much it sounds like them and like the rest. One voice or instrument carries a tune all through a song, so its notes sound alike. PopEx has no table of what a voice or a flute sounds like; it compares the song with itself. Since `melody-line-v4` it also counts how much the same pitch looks like the tune elsewhere in the song, and how likely the notes are that end where this one begins or begin where it ends. Since `melody-line-v8` the song is [looked at like this twice](#a-low-voice).
   **Is it played at all?** Also since `melody-line-v4`, the chance that a note is [played and no overtone](struck-notes.md#a-second-look-at-a-full-mix) counts, and the [soft notes](struck-notes.md#soft-notes) of the second hearing may be notes of the tune, if that chance is one in five or more. A soft note in the melody carries the mark of soft notes.
5. **The same place in the other verses** (from `stem-notes-onset-v49`, `tune-repeats-v1`, [`app/tune_repeats.py`](../app/tune_repeats.py)). Most songs play their verse and chorus more than once, and a note that is covered in one is often plain in the next. More under [The other verses](#the-other-verses).
6. **One line.** The melody is the chain of notes that is together the likeliest. Two notes that start within 60 ms of each other are never both in it. A note often seems to ring on into the next, in a hall or when a chord holds the same pitch; the next can follow all the same, at a small price, and the one before ends there (since `melody-line-v3`). Up to then two such notes were rivals, and 3 to 5% of a melody was lost although the app was sure of it. Notes that are not picked stay in the chords line, so nothing that was heard is lost.

Everything runs on the CPU with NumPy, in one or two seconds for a song.

## The model

`app/models/melody-line-v8.json` holds the trees as plain numbers (6.0 MB). `scripts/train_melody_line.py` makes it from 1,992 passages of 42 seconds, played with FluidSynth and random volumes: 500 times a song of the OpenScore Lieder Corpus (CC0), and three times about 500 songs of POP909 (MIT) with drums and bass. The pop songs are played with the tune in front, [as a band is mixed](struck-notes.md#as-loud-as-in-a-band), with all parts about equally loud (since `melody-line-v5`), and finished [as in a studio](struck-notes.md#as-in-a-studio) (since `melody-line-v8`). The tune is played

- in two songs of five by a random lead sound;
- in two of five by a made-up singer (`scripts/made_up_singer.py`): harmonics under the resonances of changing vowels, with slides, vibrato, breath and consonants, so that the trees also know a lead whose tone changes. No voice was recorded, sampled or imitated;
- in one of five on the instrument of the chords, as in a piano solo, where the tone cannot help.

The app's own note model hears each song, and the trees learn which heard notes are the tune. No song, note or sound is part of PopEx. The songs that PopEx is tested on are left out.

## Accuracy

Melody found from the full mix, F1 in percent, when `melody-line-v2` was made. None of these songs is among the training songs. For the upper six rows a note counts within 80 ms and at the right pitch, for the lower four within 60 ms.

| Songs | `melody-line-v1` | `melody-line-v2` |
| --- | --- | --- |
| 16 famous pop songs | 80 | 86 |
| 16 more well-known pop songs | 79 | 83 |
| 14 popular standards from published lead sheets | 80 | 82 |
| 10 well-known art songs, voice and piano | 60 | 73 |
| 20 graded songs | 83 | 86 |
| 8 check songs | 77 | 86 |
| 62 more art songs, played with sounds the model never heard | 76 | 81 |
| 62 more pop songs, the same | 64 | 72 |
| the 62 art songs sung by made-up singers | 54 | 64 |
| the 62 pop songs sung by made-up singers | 56 | 67 |

Of the 84 songs in the upper rows, the worst loses 4 points and the best gains 33. The share of written melody notes that belong to the melody rises from 60 to 81% in the art songs and from 81 to 89% in the famous pop songs. Until `stem-notes-onset-v10` the highest note was the melody, which gave 42 on the art songs and 69 on the famous pop songs (counted within 60 ms).

`melody-line-v3` in whole drafts of 124 songs, a note counted within 50 ms:

| Songs | `melody-line-v2` | `melody-line-v3` |
| --- | --- | --- |
| 16 famous pop songs | 76 | 79 |
| 16 more well-known pop songs | 80 | 83 |
| 8 check songs | 84 | 88 |
| 24 pop songs | 83 | 88 |
| 16 more pop songs | 76 | 80 |
| 24 pop songs with a moving bass | 78 | 83 |
| 20 graded songs | 85 | 88 |

108 melodies get better, by up to 17 points, and 5 get worse, one of them by 9. More of the written notes are right as well: 82 to 91%, depending on the songs. How strict the line is was chosen on three of the lower four rows and a set not shown; the first three rows were not looked at before. Bars, key, chord symbols, bass and drums come out the same.

`melody-line-v4` in whole drafts, from `stem-notes-onset-v27` to `v28`:

| Songs | `melody-line-v3` | `melody-line-v4` |
| --- | --- | --- |
| 16 famous pop songs | 79 | 82 |
| 16 more well-known pop songs | 83 | 86 |
| 24 pop songs | 88 | 91 |
| 16 more pop songs | 80 | 83 |
| 24 pop songs with a moving bass | 83 | 87 |
| 20 graded songs | 88 | 91 |
| 8 check songs | 88 | 93 |
| 14 popular songs from published lead sheets (within 60 ms) | 87 | 92 |
| 10 well-known art songs, voice and piano (within 60 ms) | 79 | 87 |

In the first row the wrong notes of the melody are halved (from 8.5 to 4.2%). Of the published songs none gets worse. Bass, bars, keys, chord symbols and drums come out the same.

### Beside a loud band

Until `melody-line-v5` the trees knew only songs whose tune stands out from soft drums and bass. On songs left out of the training, a note counted within 50 ms:

| 42 seconds of | F1 with `melody-line-v4` | F1 with `melody-line-v5` | Right | Found |
| --- | --- | --- | --- | --- |
| 60 pop songs, all parts equally loud | 77 | 79 | 78 → 82% | 78 → 78% |
| 60 pop songs, soft drums and bass | 80 | 81 | 82 → 85% | 81 → 81% |
| 59 art songs, voice and piano | 84 | 84 | 85 → 86% | 84 → 83% |

Whole drafts of 40 pop songs left out of the training, `stem-notes-onset-v36` and `v37`:

| | All parts equally loud | Drums far behind |
| --- | --- | --- |
| Melody right | 82.9 → 86.7% | 89.4 → 90.4% |
| Melody found | 60.9 → 63.4% | 79.9 → 80.4% |
| Accompaniment right | 76.9 → 78.2% | 80.1 → 80.4% |
| Accompaniment found | 70.7 → 72.1% | 66.0 → 66.3% |

With all parts equally loud more of the melody is right in 30 songs and less in 8, by up to 5 points. The accompaniment gains because fewer of its notes are taken for the tune. A third look at the notes was tried and gave 0.3 points more, too little for a third set of trees.

### In a finished recording

Up to `melody-line-v5` the trees had only heard plain synthesizer sound, from 900 passages. `melody-line-v6` also knows songs finished as in a studio, learns from twice as many passages and has more trees. On passages left out of the training, F1 within 50 ms:

| 42 seconds of | `melody-line-v5` | `melody-line-v6` |
| --- | --- | --- |
| 50 pop songs finished as in a studio | 71 | 73 |
| the same, all parts equally loud | 79 | 81 |
| the same, tune in front | 80 | 82 |
| 49 art songs, voice and piano | 83 | 84 |

In the lower three rows more than half of the gain comes from the number of songs, in the first one nearly all from the finished songs and the larger trees. Whole drafts of 40 pop songs, `stem-notes-onset-v41` and `v42`:

| | Finished as in a studio | All parts equally loud | Drums far behind |
| --- | --- | --- | --- |
| Melody right | 82.4 → 83.6% | 86.2 → 87.7% | 90.7 → 91.8% |
| Melody found | 54.8 → 59.3% | 63.5 → 65.7% | 80.7 → 81.5% |
| Accompaniment right | 61.9 → 63.3% | 77.7 → 78.4% | 80.1 → 80.3% |

Of the notes still missing, a quarter (finished songs) to nearly half (art songs) are in the transcription, but 50 to 150 ms beside their place: singers slide into a note, and it only reaches its pitch later. Most others are heard as well, but look more like accompaniment. The strictness of the line was tried again on the same passages and is still the best one.

### A low voice

Until `melody-line-v7` nothing below G3 could be the melody of a mix, and the trees had never met a low tune. The test songs did not show it, because POP909 notates its tunes high: 0.3% of their notes lie below G3. Most men sing lower than that for a good part of a song.

Since `melody-line-v8` the melody may go down to G2, and one in five training songs is sung by a low voice: in octaves below what is notated until the middle of the tune is below D4, but never below E2. A note that the lowest line has is not in the melody as well.

| Whole drafts of 40 songs, in percent | Melody right | Melody found | Accompaniment right | Accompaniment found |
| --- | --- | --- | --- | --- |
| Sung by a low voice | 57.9 → 82.4 | 28.7 → 60.6 | 51.7 → 57.5 | 48.4 → 48.8 |
| Sung as notated | 89.6 → 87.5 | 66.9 → 66.9 | 62.7 → 62.8 | 54.1 → 53.8 |
| Lead instruments, real drummers | 82.7 → 82.1 | 62.7 → 62.7 | 62.9 → 63.0 | 54.3 → 54.2 |
| Lead instruments, programmed drums | 85.7 → 85.7 | 66.4 → 67.5 | 66.1 → 66.4 | 55.7 → 55.7 |

"Right" is how many of the written notes were played, "found" how many of the played ones are written. Beat, bars, key and bass stay as they are. High tunes pay with some precision, about half of it in one song, whose accompaniment plays a tune of its own below the first and is now taken for a low voice. `scripts/measure_pop_songs.py --sung --low-voice` repeats the measurement.

**A third look.** Trees that know low voices take a second tune in the accompaniment for the voice more easily. So the song is looked at once more: the chances of the second look say again which notes already look like the tune, and the song settles on one of the two. On 500 passages held back from the learning this raises F1 from 82.5 to 83.4 for high tunes and from 86.9 to 88.0 for low ones. Twice as many trees, or twice as many leaves, gain 0.1. A fourth look gains 0.3 more and was left out.

### The other verses

For every tenth of a second PopEx looks for the places in the recording where the five seconds around it are most alike: by the pitch classes of all notes that may be the tune, and by the pitches of those that look like it. Up to four such places count, if they are at least half alike. For each note a third set of small trees sees

- the chance it has so far, and the likeliest other note that is struck with it;
- the chance of the same pitch at the same place of the other verses, and of any other pitch there;
- whether the pitch is heard there at all, and how alike the places are.

It works by the clock, since the tune is chosen before the beats are known. In a song that repeats nothing the trees only see the first of these. No note is added that was not heard, and no other recording is asked.

`scripts/train_tune_repeats.py` made the trees from 299 whole songs: 196 of POP909 (MIT) and 103 of the OpenScore Lieder Corpus (CC0). **They were loosened first.** More than three quarters of the songs of POP909 repeat a phrase to the millisecond, as a copy does and nobody plays. Trees that learn from them expect a machine, and a test on them flatters the result. So in training and in the tests below every song has a tempo that drifts by up to 2%, notes a little early or late (up to 35 ms for the tune and 15 ms for the band, as a standard deviation), and up to 8% of the notes of the tune left out or changed.

Whole songs left out of all training, up to four minutes of each, a note counted within 50 ms:

| | Songs | Right | Found | F1 |
| --- | --- | --- | --- | --- |
| Tune in front | 25 | 88.5 → 87.2% | 76.5 → 79.8% | 81.2 → 82.7 |
| Equally loud | 25 | 87.5 → 86.4% | 76.1 → 80.3% | 80.9 → 82.9 |
| Finished as in a studio | 24 | 85.1 → 83.8% | 65.2 → 73.6% | 72.9 → 77.8 |
| Of these 74, sung by the made-up singer | 30 | 84.5 → 83.2% | 68.6 → 75.2% | 75.4 → 78.8 |
| Art songs | 22 | 90.4 → 89.6% | 81.2 → 81.7% | 85.2 → 85.3 |

51 of the 74 pop songs gain more than a point, up to 10, and 2 lose more than one, at most 1.5. Part of the gain is that the chances are truer now, which the same trees without the repeats show: they reach an F1 of 79.5, and the repeats bring it to 81.2.

Whole drafts of 43 of these pop songs, `stem-notes-onset-v48` and `v49`:

| | All 43 | Tune in front | Equally loud | Finished as in a studio |
| --- | --- | --- | --- | --- |
| Melody right | 91.7 → 91.4% | 92.9 → 92.8% | 92.4 → 92.3% | 89.4 → 88.8% |
| Melody found | 76.2 → 82.0% | 78.4 → 82.4% | 80.3 → 85.0% | 68.9 → 78.1% |
| Accompaniment right | 77.5 → 78.4% | 81.3 → 81.9% | 79.6 → 80.4% | 70.6 → 71.9% |
| Accompaniment found | 71.1 → 70.7% | 73.7 → 73.4% | 76.0 → 75.8% | 62.4 → 61.8% |

More of the melody is found in 40 songs, by up to 17 points, and in none it is more than a point less. In single songs up to 6 points fewer of its notes are right. Tempo, key, bass and drums come out the same, bars and chords within two and a half points in any song. It takes half a second for a song and seven seconds for a recording of 24 minutes.

## One quick line over a bass

The model learned from pop songs, where a tune stands in front of chords. In music for one guitar over bass and drums it took a third of the line for the tune and left the rest in the accompaniment, though nearly all notes were heard. Since `stem-notes-onset-v57` PopEx first asks whether anything else plays there (`line_over_a_bass` in `app/single_line.py`): among the notes above the bass that are likely played, at least 85% of the starts have one note, at most 3% have three or more, and there are at least 2.5 starts a second. Then what is likely played is the tune, and the model is not asked. What is left beside the line is taken for an echo unless it is at least 90% sure.

In 16 [made-up guitar pieces](what-to-expect.md#other-styles) 30% of the tune was found before and 87% after, with 97% of the written notes right. None of 21 pop songs and 19 pieces of swing, fusion, rock and metal passes the test. One pop song with a slow tune over broken chords has as many single starts, which is why the line has to be quick. A slow line alone over a bass is still left to the model.

## How strict the line is

A note less likely than not may still belong to the tune when nothing likelier sounds there. How much help it gets was set on pop songs with soft drums. Since `stem-notes-onset-v58` it is 0.5 in log odds, 0.2 before, and 2.2 over a bass that walks (`is_walking` in `app/bass_line.py`), because the model gives the quick tunes of swing too little chance. Whole drafts, finished as in a studio:

| | Tune found | Written notes right |
| --- | --- | --- |
| 14 made-up swing pieces | 52 → 63% | 90 → 87% |
| 6 made-up rock pieces | 61 → 64% | 84 → 84% |
| 21 pop songs | 68 → 70% | 87 → 86% |

The bar lines of two swing pieces got worse, since they are partly read from the tune (92% of all before, 89% after). None of the 27 other drafts changed a bar line or a chord. The same songs were used to set the help and to measure it.

### A tune that is nearly empty

Where another instrument sounds like the tune, hardly any note is likely to belong to it, and the melody stayed nearly empty although its notes were heard. They are still likelier than the others. So since `stem-notes-onset-v71` the help grows in steps of 0.1, up to 2.5, as long as the tune sounds for less than 35% of the song (`full_enough_line` in `app/melody_line.py`).

| Songs whose melody changes | Tune found | Written notes right |
| --- | --- | --- |
| 19 of 72 songs, used to set this | 30 → 40% | 69 → 62% |
| 7 of 56 others, all of them pop | 43 → 53% | 69 → 63% |

Of the 427 notes that move from the accompaniment to the melody in these 26 songs 47% belong there. The trees give them little chance, so most of them are marked as doubtful. In the balance of found and right notes 22 songs gain and four lose or stay, pop song 374 most, from 69 to 64 points. A tune with long rests can get notes of other instruments into them. [One phrase](#one-phrase-shows-the-rest) still helps more where the tune is missed altogether.

### Under loud guitars

In metal the rhythm guitars cover the lead: much of it is only heard as [soft notes](struck-notes.md#soft-notes), and the trees give it too little chance. Since `stem-notes-onset-v61` the tune is chosen a second time where [guitars hide the bass](note-model.md#a-bass-hidden-by-guitars). The chance that a note is played at all then counts as much as what it looks like, and the help is 1.5 in log odds.

| Tune of the full mix, within 70 ms | Found | Written notes right |
| --- | --- | --- |
| 10 made-up metal pieces, used to set this | 41 → 51% | 69 → 66% |
| 4 more, not looked at before | 33 → 51% | 71 → 71% |

In whole drafts of five of them and a rock piece the accompaniment kept or gained right notes, and tempo, bar lines and bass stayed the same. The same rule for all music would cost right notes in pop songs, whose bass is not hidden, so they are not touched. Half of the lead is still missing.

### What is surely played in swing

Since `stem-notes-onset-v62` the chance that a note is played at all also counts over a walking bass, with a weight of 0.45 beside what the note looks like. The same heard notes, chosen again, within 50 ms:

| Tune of the full mix | Found | Written notes right |
| --- | --- | --- |
| 9 made-up swing pieces | 72 → 77% | 85 → 84% |
| 9 others | 66 → 70% | 77 → 76% |

In whole drafts of six of them 60% was found before and 67% after, with 78 and 76% right. Tempo, bar lines and bass stayed the same. All 18 pieces were used to choose the weight. Other music is chosen as before: a weight of 0.3 already made 7 of 27 pop songs a little worse, though fusion would gain 4 points.

### When a bass walks

A bass walks when it is quick, nearly always moves to another note, and many of its steps are one or two beats long. The last share had to be 55% up to `stem-notes-onset-v62`. Some made-up swing pieces lie right there, so a little more loudness made PopEx take them for other music. Since `stem-notes-onset-v63` it has to be 45%: swing has 53% at least, also with a master 6 dB louder that clips, and the busy basses of fusion 38% at most.

| Whole drafts | Tune found before | After | Right before | After |
| --- | --- | --- | --- | --- |
| One of 18 swing pieces as it was made | 85% | 95% | 98% | 97% |
| Three swing pieces 6 dB louder | 61% | 84% | 98% | 93% |

The other 17 pieces as they were made, and 73 pieces of other styles, are told as before. All were used to set the limit.

## Tunes in other styles

The trees above learned from pop and art songs, where a voice or a lead instrument stands out. In samba, punk, metal or drum and bass they left many notes of the tune to the chords, though they were heard. Since `stem-notes-onset-v67` other trees look once more (`tune-again-v1`, [`app/tune_again.py`](../app/tune_again.py)). They know all that the first ones know, what those found, and which notes the bass has. Their opinion counts for 65% and the older one for 35%, in log odds. Over a walking bass the chance that a note is played counts as well, as [above](#what-is-surely-played-in-swing), and the help there is 1.5 instead of 2.2.

`scripts/train_tune_again.py` makes them from 861 pieces: 540 passages of POP909 songs (MIT), two in five sung by the made-up singer, and 12 made-up pieces of each of 27 styles (`scripts/measure_styles.py`, `scripts/more_styles.py`).

With a whole style left out of the training, the tune of that style was still found better in 26 of 27 styles, by 1 to 14 points of F1: metal from 54 to 67, punk from 78 to 88, samba from 73 to 80. Swing, the one that lost, gains 3 points with the chance that a note is played, which was added for it afterwards. On 74 pop songs that no model has learned from, the melody gets 80 points as before.

Whole drafts of pieces that were not in the training, though most of their styles were:

| | Tune found | Written notes right |
| --- | --- | --- |
| 4 in rock, metal and punk | 59 → 68% | 63 → 74% |
| 6 in styles the trees have never heard, such as trap, polka and jazz waltz | 76 → 82% | 85 → 89% |
| 20 in other styles | 76 → 80% | 83 → 88% |
| 12 pop songs finished as in a studio | 70 → 69% | 83 → 83% |
| The same 12, all parts about equally loud | 72 → 71% | 88 → 91% |

Of the 30 made-up pieces 18 get clearly better, and none gets worse by more than 3 points; neither does any of the pop songs. Bass and bar lines stay as they were. All tunes are played by sampled instruments or a made-up singer, and the made-up pieces follow rules, so a real band may gain less.

## One phrase shows the rest

Where two instruments could both play the tune, as a flute and a vibraphone in a bossa nova, the trees sometimes follow the wrong one all through a song. The musician hears at once which one it is. In the piano roll of a draft of the whole mix, choose the notes of one phrase of the melody, two bars are enough, and press *Find the rest of the melody* (`app/tune_example.py`).

- The chosen notes are the tune, and the others between the first and the last of them are not. It takes at least four notes of each.
- A small regression on [how those notes sound](struck-notes.md) and how high they lie tells the two kinds apart. What it says of every other note is added to what the trees say, at each of four looks.
- The melody of the draft counts too, as far as it was right in the phrase. Where it had most of the phrase, it mostly stays.
- Notes that the musician wrote or moved stay where they are, and the notes of the bass line stay in the bass. Notes that PopEx found can be found anew from another phrase.

All of it is one step of the correction log, so one *Undo* takes it back. PopEx's moves are marked `found` in the log, and the draft stays as it was. It takes a few seconds, since the recording is listened to again.

Tried 1,016 times on 425 kept drafts of made-up songs, each time with the notes of the tune that the draft has in two bars. The numbers hold for the rest of the song, outside the phrase, and join how much of the tune is found with how much of the melody is right (F-measure, within 90 ms):

| Melody of the draft | Tries | Before | After | More than 3 better | More than 3 worse |
| --- | --- | --- | --- | --- | --- |
| below 20 | 23 | 9 | 54 | 22 | 0 |
| 20 to 40 | 35 | 31 | 57 | 33 | 1 |
| 40 to 60 | 91 | 52 | 61 | 63 | 7 |
| 60 to 80 | 259 | 73 | 74 | 74 | 24 |
| 80 and more | 608 | 90 | 90 | 22 | 22 |

In 45 more tries the phrase had too few notes. How much the draft's own melody counts was chosen on every fifth of these songs. With one note of the phrase forgotten and a wrong one added, those songs gain nearly as much (30 to 50 instead of 57 in the second row). So it is worth a press when the melody is mostly wrong, and not when a few notes are. Real recordings were not measured.

## The melody of a voice stem

With separated stems the melody comes from the voice stem. Until `stem-notes-onset-v29` a fixed rule made one line of it: of two notes that sound together the stronger one stays, and a note that is not surely struck again goes on. Whatever a separation leaves of the band where nobody sings was written as sung, and so were pieces of a note that began late.

Since `stem-notes-onset-v30` every note is judged by [the signs and the second look](struck-notes.md#a-second-look-at-a-full-mix) of the other lines, with trees of its own (now in `played-notes-v6`). They learned from 594 songs whose tune was played or, in two of five, sung by the made-up singer, mostly with the rest of the song 16 to 34 dB down. The stem is heard a second time for soft notes. The melody is then the chain of notes that is together the likeliest, and a note that is less likely sung than about one in five is left out even where nothing else sounds: in a stem a gap is a rest. A stricter limit is half a point better on the test songs, but real voices differ from those the trees know, and a hesitant singer lost half their notes to it.

On 119 songs that the trees did not see, 79% of the melody is right (precision and recall together, within 50 ms), up from 62%. Whole drafts from simulated stems, where the band is 18 to 30 dB down:

| Songs | Right notes | Sung notes found | Together (within 50 ms) |
| --- | --- | --- | --- |
| 16 famous pop songs | 93 → 97% | 87 → 91% | 80 → 84 |
| 16 more famous pop songs | 94 → 97% | 90 → 95% | 84 → 88 |
| 24 pop songs with a moving bass | 96 → 98% | 88 → 92% | 87 → 91 |
| 20 graded pieces | 96 → 99% | 91 → 93% | 90 → 93 |
| 8 short made-up songs | 98 → 99% | 98 → 100% | 96 → 97 |

## Limits

- The melody can only hold notes that the note model hears. In the ten art songs, about a fifth of the sung notes are missed or heard at another pitch.
- An instrument that plays a tune between the sung phrases is written as melody too.
- A verse that is sung quite differently from the others gains little from them, and a word that is sung on another note there can lose it. People vary more than the loosened songs above.
- A doubled melody, a duet or a riff that is louder than the lead can win.
- Where tune and chords are played on one instrument, as on a piano, the tone does not help and the other signs decide.
- The tests use sampled instruments and a made-up singer. Expect less from real recordings, and more from separated stems.
