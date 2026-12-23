# Hearing the drums

PopEx hears the kick, snare, toms, hi-hats and cymbals with `drum-voices-v2` (`app/drum_voices.py`), from the separated drums stem when there is one, otherwise from the full mix. Everything runs on the CPU with NumPy and librosa. Nothing is downloaded.

## How it works

1. **Onsets.** The spectrum is read every 10 ms. A drum hit lifts most frequencies of a band at once, while a note lifts only its own partials, so the share of rising frequencies marks the hits even under a full band.
2. **Description.** Each onset is described by how nine bands between 30 Hz and 16 kHz jump, and how they ring 30, 80 and 200 ms later.
3. **Voices.** Small decision trees give one probability each for kick, snare, tom, closed hi-hat and cymbal. They are independent, so a hi-hat is found together with the kick under it.
4. **Covered hi-hats.** A hi-hat under a kick or snare is mostly masked. With hi-hats around it, little evidence is enough, and the hit says that its neighbours suggest it. On its own, it needs clear evidence. A kick under a sure snare, or a snare under a sure kick, needs evidence of its own too.
5. **How much evidence.** In a full mix the other instruments hide part of every hit, so a kick needs a probability of 0.22, a snare or tom 0.28 and a hi-hat 0.22, and the next step keeps chance hits out. A drums stem asks for 0.45, 0.45 and 0.40. The confidence of a hit in a mix starts at 0.35, a possible hit, and grows with the evidence.
6. **Is there a drum part?** In a full mix, a pluck or a consonant can pass for a drum. A hit is kept only where at least two of kick, snare or tom, and hi-hat keep coming back within 12 seconds of it. Otherwise no drums are written and the transcription says so. A separated drums stem skips this check, unless it is at least 15 dB quieter than the recording: then the song may have no drums, and the stem holds only what the other instruments leak.

Hits that fit no voice are kept as unresolved in a drums stem, and left out of a full mix unless the evidence for some drum is stronger than against it.

## The model

`app/models/drum-voices-v2.json` holds the trees as plain numbers (292 KB). `scripts/train_drum_voices.py` makes it from 1,200 clips that the script itself composes: 960 with random parts and drum patterns, and 240 of one piano, guitar or other struck instrument playing a piece alone, all played by FluidSynth from the FluidR3 GM sound font (MIT) or by a small drum synthesiser in the script. A third of the 960 have no drums and some have drums alone; some are dulled, compressed or noisy like real files. No recording, dataset or pretrained model is involved. Running it again takes about five minutes and needs `fluidsynth` and a General MIDI sound font, which PopEx itself does not.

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

In 8 generated songs without drums, the detector before `drum-voices-v1` wrote 1,006 drum hits and v1 writes none. Eight real recordings without drums (piano, string orchestra, celesta, speech and birdsong, from librosa's example audio) also stay free of drum hits.

These songs use sampled instruments. On real recordings expect less, above all for soft brushes, rides under loud guitars and kicks that share their attack with a bass note.

## Limits

- Hi-hats that rest exactly on the kick and snare can be written there anyway: with hi-hats only between the beats, about a quarter of the written ones are such extras.
- A slapped bass or an electric piano attack can be heard as a kick.
- Open and closed hi-hats, rides and crashes are only told apart by how long they ring. The score uses broad voices for that reason.
