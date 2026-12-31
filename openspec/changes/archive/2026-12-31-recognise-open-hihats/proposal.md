## Why

An open hi-hat is one of the first things a drummer needs to read in a groove, and the Product source of truth lists open and closed hi-hats among what the MVP covers where detectable. The score, the notation (a circled x), the MIDI file (note 46) and *Hear the score* have an open hi-hat, but no recording ever gets one: the detector writes it as a cymbal, a line higher, and it sounds as a crash.

In 12 songs with real drummers on nine recorded kits, 2,421 open hi-hats are played and none is written on main. With the drums alone, 14% of the written cymbals are cymbals; most of the others are open hi-hats.

## What Changes

- A second model, `open-hihat-v1`, judges every hi-hat and cymbal that the drum voices have found: how it rings until the next stroke, beside the other hi-hats and cymbals of the same recording, and what sounds at the same place of the beats and bars around it.
- A cymbal that is probably an open hi-hat is written as one, and so is a closed hi-hat that very probably is. Where it is not clear, the broad voice stays. In phone recordings, halls and poor copies it always stays.
- Which hits are heard, their times and their confidence do not change, nor do kick, snare and toms.

## Capabilities

### Modified Capabilities

- `transcription`: an open hi-hat that is clearly heard is one.

## Impact

`app/open_hihat.py`, `app/models/open-hihat-v1.json`, `app/percussion_transcription.py`, `scripts/train_open_hihat.py`, small additions to `scripts/train_drum_voices.py` and `scripts/recorded_kits.py`, tests, docs, `THIRD_PARTY_NOTICES.md`. No new dependency and no new endpoint. About a second more per minute of music with drums. Existing drafts stay; a new draft hears a song anew.
