# Hearing the drums

PopEx hears the kick, snare, toms, hi-hats and cymbals with `drum-voices-v8` (`app/drum_voices.py`), from the separated drums stem when there is one, otherwise from the full mix. Everything runs on the CPU with NumPy and librosa. Nothing is downloaded.

## How it works

1. **Onsets.** The spectrum is read every 10 ms. A drum hit lifts most frequencies of a band at once, while a note lifts only its own partials, so the share of rising frequencies marks the hits even under a full band. They are looked for in what is left of the recording without its lasting tones; see [soft hits](#soft-hits-under-a-full-band).
2. **Description.** Each onset is described by how nine bands between 30 Hz and 16 kHz jump, and how they ring 30, 80 and 200 ms later, once in the whole recording and once without its lasting tones. A close view of the lows, 32 to 248 Hz in steps of 11 Hz, follows them from before the hit to 200 ms after it.
3. **Voices.** Small decision trees give one probability each for kick, snare, tom, closed hi-hat and cymbal. Which of these are [open hi-hats](#open-hi-hats) is judged at the end. They are independent, so a hi-hat is found together with the kick under it.
4. **The rest of the recording.** A second set of trees weighs what the first says about an onset against what happens around it; see [covered hits](#covered-hits). A hi-hat under a kick or snare is found this way too. A kick under a sure snare, or a snare under a sure kick, needs evidence of its own: 0.80 for the kick, since a bass note that starts with the snare sounds much like one, and 0.50 for the snare.
5. **How much evidence.** In a full mix the other instruments hide part of every hit, so a kick needs a probability of 0.34, a snare or tom 0.40 and a hi-hat 0.33, and the next step keeps chance hits out. A drums stem asks for 0.45, 0.45 and 0.50. The confidence of a hit in a mix starts at 0.35, a possible hit, and grows with the evidence.
6. **Is there a drum part?** In a full mix, a pluck or a consonant can pass for a drum. A hit is kept only where at least two of kick, snare or tom, and hi-hat keep coming back clearly, with a confidence of 0.5 or more, within 12 seconds of it. Otherwise no drums are written and the transcription says so. Where fewer than one hit in five is a sure one, the trees for [phone recordings](#phone-recordings-halls-and-poor-copies) have to hear a drum part as well, or the part has to [sound like drums](#drums-behind-loud-guitars). A separated drums stem skips this check, unless it is at least 15 dB quieter than the recording: then the song may have no drums, and the stem holds only what the other instruments leak.

Hits that fit no voice are kept as unresolved in a drums stem, and left out of a full mix unless the evidence for some drum is stronger than against it.

## Covered hits

Under a full band most kicks fall together with a bass note, and hi-hats drown in guitars and voices. The hit is still heard as an onset, but not clearly as a drum. Since `drum-voices-v3` three things help:

- **The lows up close.** A kick thumps: its pitch falls and it is gone after a tenth of a second. A bass note hums on at its own pitch. In wide bands the two look alike.
- **The rhythm.** The second look finds the distances at which this recording repeats itself (about half a beat, a beat and a bar) and asks whether the same drum sounds there. It reads 24 seconds at a time, so a changing tempo does no harm.
- **This drummer's own drums.** From the clear hits it learns what the kick, snare and hi-hat of this recording sound like, and compares every onset with them.

A hit is only written where an onset was heard. The rhythm never fills in a drum at a silent place, and a hit that is clear by itself needs no others around it.

## Drums behind loud guitars

Behind distorted guitars few drum hits are sure ones, and the chugging of such guitars passes for kicks and hi-hats. Up to `stem-notes-onset-v64` a part was dropped as a whole when fewer than one hit in twelve was sure and the trees for phone recordings heard nothing. That took all drums from 2 of 36 new made-up metal songs, in one of them 546 hits of which 92% are clear, while three bands without drums kept 45, 320 and 357 hits that nobody played.

What the guitars do not pass for is a snare. Since `stem-notes-onset-v65` such a part needs a clear snare or tom in at least 2.5% of its hits, and with these either one sure hit in twelve, or 60% clear ones. From one sure hit in five on, as in swing that is nearly all ride cymbal, it needs neither.

One of the two songs gets its drums back, and another that lost them only when it began with a count-in or without bass: about half of their hits are found, and in the second the tempo is right again. The three bands without drums have none written. Nothing else changes in 127 songs without drums, 56 metal songs with them and 227 other recordings with drums, among them 20 songs with and 20 without drums made after the limits were set. All of these are played by sampled instruments.

## Kicks and snares that nobody plays in jazz

A jazz drummer often plays the ride cymbal and the pedal hi-hat alone. Without separated stems the plucked bass then passes for a soft kick, and brushes or the piano for a snare, all through the song. Since `score-pipeline-v76` a drum is left out of the score of a song that swings when none of its strokes is sure (`app/jazz_kit.py`): the surest tenth of them must reach a confidence of 0.95 for the kick and 0.87 for snare and toms. The review notes say how many strokes were left out. The raw transcription keeps them, and you can [write them](drum-timing-corrections.md).

Measured on made-up pieces drafted from the sound, shares of the written strokes that are true:

| | Before | Now |
| --- | --- | --- |
| 19 jazz waltzes | 53% | 90% |
| 8 swing pieces | 52% | 81% |
| 9 jazz ballads with brushes | 69% | 92% |
| 14 swing pieces with a kick or a snare | 85% | 87% |

No true stroke is lost in any of them, nor in 3 shuffles and 2 slow blues. The rule does not touch the other 292 drafts at hand, which do not swing. A kick that is played so softly all through a song that no stroke is sure would be left out too.

## Phone recordings, halls and poor copies

A phone in a rehearsal room, a hall that rings on or a copy at 64 kbit/s blurs what the trees above listen for, and a whole drum part could go missing. The slower half of such songs was then also counted twice as fast, since the drums say where the beat is. MP3 from 96 kbit/s on, AAC and Opus are not a problem.

Since `stem-notes-onset-v20` a full mix gets a second opinion from trees of their own, now `drum-voices-worn-v4`, the same kind of trees taught with such recordings too. It is taken only when

- the usual trees hear less than 60% of the onsets of the drum part it hears, and
- that part goes through at least 40% of the recording.

A kick needs a probability of 0.35 there, a snare or tom 0.45 and a hi-hat 0.35. Once the part is known, 0.15, 0.20 and 0.15 are enough for each hit, and the transcription and the score say that the drums sound far away or dull. All other recordings keep the hits of the usual trees.

Phone memos of 16 pop arrangements, none of them used for teaching or for choosing these numbers, each in a made-up room of its own; from 0 to 100:

| | before | now |
| --- | --- | --- |
| Kick | 3 | 75 |
| Snare and toms | 7 | 86 |
| Hi-hats and cymbals | 10 | 65 |
| Bar lines of the draft | 68 | 91 |
| Heard notes written in the right place | 38 | 85 |

Files that end low, as from a phone call, are the limit: of 20 songs with drums, 19 kept a drum part with nothing above 5,500 hertz and 13 with nothing above 4,000. When no drums are heard in a file with at most 11,025 samples per second, the score says so and why.

On 93 recordings of songs and practice pieces with good sound nothing changed. 160 pop arrangements without drums, half of them as phone memos, and 93 worn copies of pieces for one or a few instruments got no drums. The rooms and microphones are simulated; no real phone recording was measured. A very wet hall or an old phone that cuts everything below 180 Hz still loses most drums.

`scripts/train_drum_voices.py --worn` makes the model (3.5 MB) from 6,700 clips in about three hours. Another order of the clips gives slightly other trees.

## Drums in a finished recording

In a studio every part goes through amplifiers, rooms and tone controls, and a compressor presses the whole. Snares then hiss, guitars crackle and hi-hats sink into the rest. Up to `drum-voices-v3` the trees knew little of that. Since `drum-voices-v4` (`stem-notes-onset-v41`) they also learn from 1,200 clips finished this way (`scripts/studio.py`).

They had also never met a drummer without a hi-hat, and so they wrote one onto the snares of songs that have none. Now one drummer in eight leaves it alone.

Drums of 40 pop songs finished as in a studio, shares of the written hits that are true and of the true hits that are written:

| Voice | v3 | v4 |
| --- | --- | --- |
| Kick | 94 / 89 | 96 / 90 |
| Snare and toms | 68 / 77 | 74 / 83 |
| Hi-hats and cymbals | 86 / 83 | 88 / 91 |

In the eight of them without hi-hats, 306 were written before and 216 are now, most of them with a low confidence and 150 in one song.

Mixed with all parts equally loud, 93% of the written hits of these songs are true and 95% are found (v3: 93 and 96), and the tempo is right in all 40 (v3: 39). With the drums far behind, 86% are true and 76% found (v3: 87 and 77). None of 76 pop arrangements without drums, half of them finished, gets a drum part.

## A singer is no hi-hat

An *s* is a short bright noise, and so is a hi-hat. Up to `drum-voices-v4` the trees had never met a voice: the tunes of their clips were played by sampled instruments. Under a singer they wrote hi-hats at the consonants and at breathy starts of vowels, and since the drums say where the beat is, some songs were then counted twice as fast.

Since `drum-voices-v5` (`stem-notes-onset-v45`) they also learn from 1,200 clips with a made-up singer (`scripts/made_up_singer.py`), who sings vowels with the hisses, stops and breaths of speech. In one clip in six this voice is alone. A hi-hat can also be alone, as in many an intro, so 120 clips have a drummer who plays little else. No voice was recorded, sampled or imitated.

40 pop songs with such a singer, finished as in a studio:

| | v4 | v5 |
| --- | --- | --- |
| Written drum hits that are true | 72% | 80% |
| True drum hits that are written | 88% | 88% |
| Songs with the right tempo | 30 | 37 |
| Bar lines | 88% | 95% |

And 13 bands with one real singer, whom the trees never heard, as loud as the band; shares of the written hits that are true and of the true hits that are written:

| Voice | Without the singer, v4 | With the singer, v4 | With the singer, v5 |
| --- | --- | --- | --- |
| Kick | 100 / 98 | 97 / 95 | 95 / 95 |
| Snare | 81 / 92 | 62 / 88 | 67 / 85 |
| Hi-hats and cymbals | 87 / 92 | 58 / 82 | 68 / 84 |

A third of the hi-hats under that singer are still not played by anyone. Most of them have a low confidence. The second opinion for [phone recordings](#phone-recordings-halls-and-poor-copies) needed the same lesson. It heard a drum part in 8 of 41 sung songs without a drummer, and with `drum-voices-worn-v2`, taught with 1,800 sung clips more, in one. In 20 phone memos of songs with drums it finds as many hits as before, and 80% of the written hi-hats are true instead of 74.

Separated drums gain too. Where a singer leaks into the stem 10 dB below the drums, 85% of its hi-hats are true (v4: 78), and a hi-hat alone from a drum machine is always heard; v4 missed half of the strokes.

In songs with a sampled lead it is about a draw. 91% of the written hits are true when all parts are equally loud (v4: 93), 88% in finished songs (86) and 85% with drums far behind the rest (86), where 73% are found (76). One song in 40 of the finished ones now has a wrong tempo, and one with soft drums loses its bar lines.

## A lively drummer

Real drummers play some strokes softly and others hard. A kick may be hardly struck under a loud hi-hat, soft strokes of the snare fill the gaps, the hi-hat opens and is closed with the foot. Up to `drum-voices-v5` the trees had never met that: their drummers always struck the kick clearly and the snare louder than the hi-hat.

Since `drum-voices-v6` (`stem-notes-onset-v51`) they also learn from 1,200 clips with a drummer whose limbs each have a touch and a timing of their own (`LivelyDrummer` in the script), who fills, pushes and never plays two bars alike. The drummer is made up. No recorded one was used for teaching.

Measured with 24 pop songs and the drummers of the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove), a minute each; shares of the written hits that are true and of the true hits that are written. Strokes that are hardly touched do not count as missing:

| | Kick, v5 | v6 | Snare and toms, v5 | v6 | Hi-hats and cymbals, v5 | v6 |
| --- | --- | --- | --- | --- | --- | --- |
| Real drummers, finished as in a studio | 88 / 57 | 84 / 68 | 76 / 76 | 85 / 76 | 88 / 81 | 87 / 82 |
| Real drummers, finished, with a singer | 87 / 58 | 82 / 66 | 74 / 75 | 84 / 75 | 84 / 80 | 84 / 81 |
| Real drummers, the drums alone | 98 / 92 | 97 / 95 | 87 / 92 | 91 / 92 | 93 / 85 | 91 / 87 |
| Made-up drummer, finished as in a studio | 98 / 90 | 97 / 92 | 78 / 82 | 81 / 81 | 87 / 91 | 87 / 94 |

How much evidence a hit needs was chosen on these songs, so the table is a little kind to v6. In whole drafts of 40 other songs with real drummers, 88% of the written hits are true (v5: 84) and 73% are found (72). A fifth of the soft kicks was not even heard as an onset under a full band, and no tree can name those.

## Soft hits under a full band

A hit is only written where an onset is heard, and under a full band guitars, voices and bass move all the time. In ten songs with real drummers only 63% of the kicks and 53% of the snares had an onset. Notes last and hits do not. So since `drum-voices-v7` (`stem-notes-onset-v54`) onsets are looked for in what is left of the recording without its lasting tones (`app/second_view.py`), where 81% of these kicks and 71% of the snares have one. What kind of drum it is, is judged there and in the whole recording. This takes about one second more per minute of music.

21 songs of 45 seconds each, none of them used for teaching; shares of the written hits that are true and of the true hits that are written. The real drummers are those of the Groove MIDI Dataset. Strokes that are hardly touched do not count as missing:

| | Kick, v6 | v7 | Snare and toms, v6 | v7 | Hi-hats and cymbals, v6 | v7 |
| --- | --- | --- | --- | --- | --- | --- |
| Real drummers, finished as in a studio | 85 / 69 | 87 / 78 | 77 / 66 | 80 / 72 | 91 / 83 | 88 / 90 |
| Real drummers, finished, with a singer | 83 / 68 | 87 / 80 | 76 / 64 | 81 / 71 | 87 / 81 | 84 / 88 |
| Made-up drum parts, finished as in a studio | 96 / 88 | 92 / 95 | 84 / 80 | 87 / 91 | 69 / 91 | 67 / 95 |
| Real drummers, the drums alone | 98 / 95 | 96 / 94 | 83 / 87 | 85 / 88 | 93 / 86 | 92 / 89 |
| Real drummers, as phone memos | 74 / 49 | 75 / 53 | 89 / 59 | 91 / 59 | 89 / 63 | 91 / 69 |

The evidence that a hit needs is the same as before. In 164 recordings of 41 songs without drums, half of them sung and half of them phone memos, four got a drum part with v6 and none does with v7.

Whole drafts of 40 songs of 90 seconds, each played in four ways:

| | Drums right, v6 | v7 | Found, v6 | v7 | Bar lines, v6 | v7 |
| --- | --- | --- | --- | --- | --- | --- |
| Real drummers | 88 | 88 | 73 | 81 | 96 | 94 |
| Real drummers, with a singer | 84 | 85 | 72 | 81 | 95 | 95 |
| Real drummers, with a low voice | 84 | 85 | 71 | 80 | 97 | 97 |
| Made-up drum parts | 89 | 88 | 86 | 91 | 98 | 96 |

More hits do not always help to count. Among these 160 drafts, four have clearly worse bar lines than before and one better ones, and a song that is hard to count is now written twice as fast in one of its four versions. In 42 other songs with made-up drum parts, 96% of the bar lines are right (v6: 95), 90% of the written hits (88) and 89% of the true ones are found (86).

The trees for phone memos hear more too, and would have written hundreds of false hits into three clean songs. So they are now believed only where a drum part is clear to them; how clear was chosen on 240 recordings, 80 of them without drums. One of these 80 gets four stray hits.

## Real drum kits

Up to `drum-voices-v7` the trees had learned from two related sound fonts and a small synthesiser. They knew those kits rather than drums. A plain rock beat on a recorded kit, with no other instrument, was often not recognised although every hit had an onset: with one kit, heard from a distance, not one of 24 hits. Another sound font was heard well, so earlier measurements did not show it.

Since `drum-voices-v8` (`stem-notes-onset-v55`) half of the drummers in the training clips play one of seven recorded kits ([sources and licenses](../THIRD_PARTY_NOTICES.md#drum-voice-model-made-for-popex)). In every clip the script mixes the near and the distant microphones differently, tunes and damps the drums and colours their sound. The trees also have twice as many leaves.

What counts is a kit the trees have never heard. So the trees were also taught four times with one or two of the kits left out, and judged on those. The drummers are those of the Groove MIDI Dataset, 18 songs of a minute with each kit; the numbers are F1 within 50 ms in percent, the average of the seven kits:

| Kits never heard in teaching | Kick, v7 | v8 | Snare and toms, v7 | v8 | Hi-hats and cymbals, v7 | v8 |
| --- | --- | --- | --- | --- | --- | --- |
| A band, finished as in a studio | 57 | 62 | 48 | 63 | 70 | 74 |
| The drums alone, as a full mix | 77 | 82 | 56 | 70 | 80 | 82 |
| The drums alone, as a drums stem | 64 | 82 | 50 | 70 | 70 | 81 |
| Phone memos | 56 | 57 | 49 | 62 | 61 | 62 |

Six of the seven kits are heard better. The seventh, Swirly Drums, is heard worse in a band (kick 43 and 26, snare 41 and 32) while it is left out: it rings in a big room, and its kick makes the snare rattle, as no other kit here does. So a kit unlike all of these can still go wrong. The trees in PopEx have learned from all seven.

The trees of this table were fewer (160 instead of 400), and its phone memos were heard with the second trees of v7. How much evidence a kick needs was chosen on these songs, so the table is a little kind to v8.

Whole drafts of 40 songs of 90 seconds, each played with one of the seven kits by a real drummer and finished as in a studio: 80% of the written hits are right (v7: 68) and 73% of the true ones are found (56). The bar lines stay as they were (91%). These are the final trees, which know the kits, so expect a little less with your own recordings. The larger trees take about a second longer for four minutes of music.

In whole drafts of the usual 40 songs, played with a sound font, little changes: 85 to 90% of the written hits are right (v7: 85 to 88) and 81 to 91% are found (80 to 91). One song of the 160 drafts is now counted at another tempo, and another one, which had no right bar line, has 40%.

In 240 recordings of 40 songs without drums, half of them phone memos, none gets a drum part. The new trees alone would have written one into two recordings of the same song, with hardly a sure hit in it. The second opinion hears nothing there, and that decides. This rule was made for that song, so others may still get through.

A drum kit without a hi-hat can still get some: with two of the seven kits, up to one for every four kicks and snares.

## Open hi-hats

Up to `stem-notes-onset-v55` an open hi-hat was written as a cymbal, a line higher, and sounded as a crash. The trees know five voices, and an open hi-hat rings for as long as a cymbal does. How long and how bright either of them rings differs as much between drum kits as between the two.

Since `stem-notes-onset-v56` a second model, `open-hihat-v1` (`app/open_hihat.py`), judges each hi-hat and cymbal once they are found:

- **How it rings until the next stroke.** Twelve bands above 700 Hz are followed every 10 ms. An open hi-hat fades slowly and stops at once when the foot or the next stroke closes it.
- **Beside the others.** Each one is compared with the other hi-hats and cymbals of the same recording, above all with its closed hi-hats. With fewer than nine there is nothing to compare, and none becomes open.
- **What the drummer usually does.** Drummers open the hi-hat at the same place of every bar, so the judgement of the strokes before and after, and of those half a beat, a beat and a bar away, counts too.

A cymbal becomes an open hi-hat with a probability of 0.6, a closed hi-hat with 0.8. Below that the broad voice stays, and it always stays where the drums sound far away or dull. No hit is added, removed or moved, its confidence stays, and kick, snare and toms are not touched.

`scripts/train_open_hihat.py` makes the model from 3,700 generated clips with made-up drummers who use the hi-hat foot in different ways, or change between hi-hat and ride. Seven recorded kits play most of them, often with cymbals that fade faster or slower than they really do. No recording of music, dataset or pretrained model is involved. The two probabilities were chosen on such clips, with kits left out, so that 1 ride in 100 is lost. On 20 songs with real drummers that are not in the tables, 0.5 was compared with 0.6: it finds a few more and loses twice as many rides, so 0.6 stayed.

Measured once, after everything was fixed, on 20 more songs that nobody had looked at, played by drummers of the Groove MIDI Dataset. Nine kits play them. Two of these, Naked Drums and SM Drums, were never used for teaching anything in PopEx. For each of the other seven the open hi-hat model was taught once more without it. (The trees that find the hits know these seven.) Shares of the written hits that are true and of the true hits that are written:

| Open hi-hats | Before | Two kits never used | Seven kits left out | All nine |
| --- | --- | --- | --- | --- |
| The drums alone, as a full mix | 0 / 0 | 93 / 41 | 82 / 39 | 84 / 40 |
| The drums alone, as a drums stem | 0 / 0 | 94 / 41 | 82 / 39 | 85 / 40 |
| A band, finished as in a studio | 0 / 0 | 94 / 28 | 80 / 12 | 85 / 16 |
| Phone memos | 0 / 0 | 99 / 19 | 92 / 8 | 94 / 10 |

So an open hi-hat that is written is mostly right, and more than half of them are still missed, in a band five of six. A missed one is written as before, as a cymbal or a closed hi-hat.

What it costs, all nine kits:

| | Written cymbals that are true, before | Now | True cymbals written, before | Now | Closed hi-hats, before | Now |
| --- | --- | --- | --- | --- | --- | --- |
| The drums alone, as a full mix | 36 | 45 | 66 | 64 | 77 / 83 | 78 / 83 |
| The drums alone, as a drums stem | 39 | 49 | 66 | 63 | 83 / 80 | 84 / 80 |
| A band, finished as in a studio | 34 | 37 | 58 | 57 | 67 / 72 | 68 / 72 |
| Phone memos | 28 | 31 | 36 | 36 | 62 / 46 | 62 / 46 |

With the drums alone, 136 of 3,600 rides and crashes that were written as cymbals are now open hi-hats (4%), and in a band 17 of 2,978 (1%). Of 20,147 closed hi-hats that were right, 80 became open in the first case, and 28 of 17,313 in the second.

The kit matters. On eight of the nine 80 to 99% of the written open hi-hats are true with the drums alone. On the ninth, Unruly Drums, only 43% are: its closed hi-hat is loose and washes like an open one. It takes about a second more per minute of music with drums.

## One drum alone

A full mix gets drums only where at least two kinds of drum are clearly heard several times within 12 seconds. That keeps clicks, plucks and the *s* of a singer out of songs without drums. Up to `stem-notes-onset-v46` it also removed the start of a song that begins with a hi-hat, and a verse in which only the hi-hat goes on, even when a full drum part followed.

Once a song has a drum part of at least 24 onsets, one kind of drum is enough: onsets with 8 or more clear hits of it within 6 seconds before and after are drums as well.

41 pop songs of a minute each, with only the hi-hat in the first half and the full kit after it. Counted are the hits of the first half:

| | Found before | Now | Of the written ones right, before | Now |
| --- | --- | --- | --- | --- |
| All parts equally loud | 33% | 97% | 87% | 94% |
| Finished as in a studio | 26% | 81% | 84% | 92% |
| Finished, with a singer | 31% | 81% | 73% | 84% |

With the full kit from the start nothing changes. Where nobody drums in the first half, 5 hits more are written in all 123 mixes together (156 instead of 151). In 164 mixes of the same songs without any drums no hit is written, before and now.

## The model

`app/models/drum-voices-v8.json` holds the trees as plain numbers (3.5 MB). `scripts/train_drum_voices.py` makes it from 5,920 clips that the script itself composes: 1,200 with random parts and drum patterns, 400 of one piano, guitar or other struck instrument playing a piece alone, 1,200 more of both kinds finished as in a studio, 1,200 with a singer, half of them finished, 1,800 with a lively drummer, half of them finished and a quarter sung as well, and 120 with little but a hi-hat. FluidSynth plays them with the FluidR3 GM and MuseScore General sound fonts (both MIT). Half of the drummers play a [recorded kit](#real-drum-kits), the others one from the sound fonts or a small drum synthesiser in the script. A third of the clips with several parts have no drums and some have drums alone; some are dulled, compressed or noisy like real files. The drummers vary what they play from bar to bar, so that a repeat is a hint and not a rule. No recording of music, dataset or pretrained model is involved. Running it again takes about an hour and a half and needs `fluidsynth`, the two sound fonts and the kits, which PopEx itself does not.

## Accuracy

F1 within 50 ms, in percent, on songs that are not part of the training clips:

| Songs | Voice | Before (`baseline-onset-bands-v1`) | `drum-voices-v1` |
| --- | --- | --- | --- |
| 7 generated songs, full mix | kick | 46 | 85 |
| | snare | 42 | 98 |
| | hi-hats and cymbals | 2 | 91 |
| Same songs with other drum kits (14) | kick / snare / hats | 64 / 44 / 5 | 92 / 93 / 94 |
| Drums alone (35) | kick / snare / hats | 73 / 35 / 49 | 100 / 99 / 95 |

`drum-voices-v2` differs in two ways. Drums in a mix are heard more often (44 mixes of generated and famous pop songs, kick / snare / hats):

| Songs | v1 | v2 |
| --- | --- | --- |
| 20 graded songs | 72 / 85 / 85 | 77 / 85 / 86 |
| 8 check songs | 91 / 99 / 94 | 93 / 98 / 95 |
| 16 famous pop songs with generated drums | 78 / 97 / 82 | 81 / 97 / 84 |

And a piece played on one instrument no longer gets a drum part. Of 120 piano and guitar arrangements of pop songs, 14 did with v1 and none with v2; with the sounds of two other sound fonts it was 5 of 60 and is 2 of 60. Of 12 classical piano pieces, 5 did and none do.

`drum-voices-v3` finds the covered hits. These are the shares of the true hits that are written, and of the written hits that are true, from the full mix:

| Songs | Voice | v2 | v3 |
| --- | --- | --- | --- |
| 29 famous pop songs with syncopated grooves, fills and bars that vary | kick | 41 / 98 | 83 / 92 |
| | snare and toms | 77 / 98 | 87 / 98 |
| | hi-hats and cymbals | 76 / 93 | 91 / 93 |
| 32 famous pop songs with the same simple beat in every bar | kick | 65 / 99 | 98 / 97 |
| | snare | 94 / 99 | 99 / 99 |
| | hi-hats and cymbals | 75 / 99 | 94 / 99 |
| 17 graded songs | kick | 68 / 89 | 87 / 94 |
| | snare and toms | 84 / 97 | 91 / 99 |
| | hi-hats and cymbals | 82 / 97 | 94 / 98 |

With separated stems both versions find 95% or more of nearly every voice. None of 120 pieces on one instrument gets drums (v2: 2), and none of 12 classical piano pieces.

In 8 generated songs without drums, the detector before `drum-voices-v1` wrote 1,006 drum hits and v1 writes none. Eight real recordings without drums (piano, string orchestra, celesta, speech and birdsong, from librosa's example audio) also stay free of drum hits.

These songs use sampled instruments. On real recordings expect less, above all for soft brushes, rides under loud guitars and kicks that share their attack with a bass note.

## Limits

- Hi-hats that rest exactly on the kick and snare can be written there anyway, more so with a recorded kit whose snare rattles.
- A drum part that is very soft throughout can be left out of a full mix, because nothing in it is clear. In one of 14 jazz standards the soft drums of a slow waltz are.
- A kick that is played only once, under a loud bass note, is still easily missed.
- A slapped bass or an electric piano attack can be heard as a kick.
- More than half of the open hi-hats are still written as a cymbal or a closed hi-hat, more so in a band ([how well it works](#open-hi-hats)). Rides and crashes share one voice. **Change matching hits** in the score mends a whole groove at once.
