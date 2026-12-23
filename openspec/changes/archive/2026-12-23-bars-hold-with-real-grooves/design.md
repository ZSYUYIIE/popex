## Context

Two rules decided so far. `halved_beats` drops every other beat only when nothing plays between them, which sixteenth hi-hats always do. `_bar_phase` looks for a backbeat, or for a half-time beat that is clear in three quarters of the hits.

## Decisions

- **One decision instead of two.** Tempo level and beat 1 depend on each other: a snare on every fourth pulse is beat 3 of a fast bar or beats 2 and 4 of a slow one. Each of the twelve ways to count gets one chance.
- **Learn it from real songs with made-up drummers.** POP909 (MIT) has notes, chords and bar lines but no drums, so the training script makes up a drummer and a bass for every passage and loses, adds and moves notes as a transcription does. No audio is needed: 3,839 passages take 40 seconds.
- **Doubt stays visible.** The made-up songs are cleaner than real transcriptions, so the log odds count 40%. A bar start is called confirmed from a chance of 0.75; on the test songs, 40 of 41 of those were right.
- **The musician comes first.** With a tempo they set, only the start of the bar is looked for. A bar line, a time signature or tapped beats decide by themselves.

## Risks

- A song at 144 with a half-time beat and one at 72 with a backbeat sound the same. The usual length of a bar tips the scale, so a fast half-time song can be written slow. The musician can set the tempo.
