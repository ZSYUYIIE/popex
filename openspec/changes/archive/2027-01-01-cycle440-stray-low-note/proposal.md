## Why

A line written for an instrument is moved by whole octaves to where the instrument plays. One stray note far below the line, such as a bass note that was taken for the melody, could then fall below the lowest note that MusicXML can write. The part was refused with an error, on the page and as a download. Found by writing 60 random songs for every instrument: 2 of them failed.

## What Changes

- Such a note is written in the nearest octave that exists. All other notes stay as they were.

## Impact

- `app/written_for.py` and tests.
