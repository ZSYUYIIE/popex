# Hear lively drummers

## Why

Real drummers were measured for the first time in Cycle 328. In 40 pop songs finished as in a studio, 87% of the strokes of a made-up drummer are written, but only 72% of those of real ones. Of kicks of middling strength about 57% are written, and many loud hi-hats are written as a snare.

The model never met such playing. Its made-up drummers never strike a kick softly, hardly ever open the hi-hat, never use its pedal, and always play the snare louder than the hi-hat.

## What changes

- `drum-voices-v6` also learns from 1,200 clips with a `LivelyDrummer`: each limb has its own touch and timing, soft strokes fill the gaps, the hi-hat opens and is closed with the foot, fills grow, and no two bars are alike. No recording and no recorded drummer is involved.
- It has met more drums and says so more freely, so a full mix asks for more evidence: 0.28 for a kick, 0.40 for a snare or tom and 0.33 for a hi-hat. A hi-hat in a drums stem needs 0.50.
- The model for phone recordings, `drum-voices-worn-v2`, stays, with the evidence it needed before.

## Not in this change

Four of the 40 songs lose their bar lines because the beat tracker slides half a beat to the side under syncopated drums. Five slow ones are counted twice as fast. Neither comes from the drum model.
