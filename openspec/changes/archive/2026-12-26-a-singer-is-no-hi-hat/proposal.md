# A singer is no hi-hat

## Why

Cycle 258 found hi-hats written at the consonants of a singer. The made-up singer of that cycle hissed only softly and ended at 11 kHz. With consonants as people make them, 40 songs lose much more: 72% of the written drum hits are right instead of 86, and the false hi-hats make ten songs count at the wrong tempo. A real singer over ten bands takes the hi-hats from 87% right to 58%, and the snares from 81 to 62%.

The trees that tell the drums apart never met a voice. Their clips have sampled instruments for the tune.

## What changes

- `drum-voices-v5` learns from 1,200 more clips with a made-up singer, half of them finished as in a studio, one in six a voice alone, and from 120 of a drummer who plays little but a hi-hat, so that this stays one.
- `drum-voices-worn-v2`, the second opinion for phone recordings, learns from 1,800 more. It heard drums in 8 of 41 sung songs without a drummer, and now hears some in one.
- The made-up singer can sing with the hisses, stops and breaths of speech, up to 16 kHz.
- `scripts/measure_pop_songs.py --sung` has this singer.
