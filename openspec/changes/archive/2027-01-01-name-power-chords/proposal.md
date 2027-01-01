# Name power chords

## Why

Guitars in rock and metal often play a root and a fifth without a third. PopEx always wrote such a chord as major or minor (issue #899): on made-up pieces the whole symbol was right for 36% of the time in rock and never in metal.

## What Changes

- Chords without any third are named as power chords (`C5`) in songs that use them on two roots or more.
- A bass on the fifth is written after the slash (`C5/G`).
- `scripts/measure_styles.py` measures drafts of made-up swing, fusion, rock, metal, clean guitar and piano pieces.

## Impact

- Spec: chord-symbols
- Code: `app/power_chords.py`, `app/audio_chords.py` (`audio-chords-v14`), `app/slash_chords.py`, `app/chord_sevenths.py`, `scripts/measure_pop_songs.py`
- Saved scores keep their chords until they are drafted again.
