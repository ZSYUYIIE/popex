# Hear the written notes

A wrong note is heard sooner than it is seen. Beside the recording and its stems, the review can play the score itself ([`app/score_audio.py`](../app/score_audio.py), `score-audio-v3`).

## Where

- On a recording, under **Listen to**: *Written notes*, *Recording left, written notes right*, or *Recording with a count*.
- In the notation, under **Hear**, with the same choices.

Both play the score as it stands, with the corrections. Changing the sound while it plays goes on from the same moment, and so does a correction: the bar can be heard with the note as it is now. In the notation, the original prediction is heard while it is shown.

## Only your part, or without it

When the notation shows one part, **Hear** also offers that part, named after it:

- *Only bass: recording* and *Without bass: recording* play the separated stems of the recording: the bass alone, or the band without it, to play the part yourself. They are offered when the part was written from a stem, so not for the estimated lines of a full mix.
- *Only bass: written notes* and *Without bass: written notes* do the same with the written notes, with or without stems.
- *Both, only bass notes right* puts the recording on the left and the written notes of the part alone on the right.

Another part takes over the same choice. Where it is not offered, the written notes take the place of the recording, and with the full score the whole band is heard again.

A separated stem holds traces of the other instruments, and the band without it keeps traces of it. That is as good as the separation is.

## Counted in

In the notation, *Count in* plays clicks before the music starts, higher on beat 1: one bar of them, or two bars where a bar has only two beats, as fast as the bars that follow and at the chosen speed. The bar that comes is marked meanwhile, and Stop ends it. With *Repeat* on, only the first time round is counted, so the bars go round without a gap. The choice is kept in this browser.

## The count

*Recording with a count* clicks on every beat of the score over the recording, higher on beat 1; 6/8 and 12/8 are counted in dotted quarters. If the high click falls on the "one" you feel, the bars are right. If it falls on another beat from some bar on, that is where the bar lines, or a shorter bar, need correcting.

On the recording page, *Hear the count* under *How the song is counted* plays it from the bars shown to the end of the song. Below it, each line says what can sound wrong and opens the setting that mends it: the clicks are too fast or too slow (tempo), the bars are too long or too short (time signature), the higher click is not on beat 1 (bar lines), or it is right in one part of the song and off in the rest (a shorter bar). The player names the bar that sounds. Stop where the count goes wrong or comes right, and one press puts the shorter bar in for you.

## How it works

Every beat is placed where the recording has it: a bar starts at the second its bar line was heard, and the beats are spread evenly between it and the next. So bar 12 of the written notes starts together with bar 12 of the recording, also when the band speeds up, a bar is shorter, or offbeats swing (they are played at the swing the score records). When a recording opens inside bar 1, the beats of that bar are as long as those of bar 2.

The sound comes from a small synthesizer of sines and noise in numpy, tuned as the recording is. The tune is in front, then the bass, then the chords; the drums have one sound for each voice of the score. Nothing is downloaded, and no instrument is imitated: it is for checking notes, not for listening pleasure.

The file is written to `playback/` beside the score when it is first asked for (about a fifth of a second for a song of four and a half minutes, two seconds with the recording beside it). Its name follows its contents, so a correction makes a new one. The recording without a part is the sum of the other three stems, in their own quality. The six newest files are kept.

`GET /api/jobs/{id}/score/saved/audio?sound=written|together|count&view=corrected|original` returns 16-bit WAV at 22,050 Hz, in ranges where asked. `part=` with the id of an export part and `hear=only|without` limits it to that part or to the others; `sound=recording` is allowed with them, and returns the stems. In the score details, `exportParts[].stem` names the stem a part can be heard in, or is null.

## Limits

- One part can be heard alone or left out, not several.
- Notes are as loud as their part, not as they were played. Drum hits follow their measured strength.
- The bar times are those of the draft. If they are wrong, the written notes are wrong together with them.
