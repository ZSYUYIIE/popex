# Follow the beat on the notes when nobody drums

## Why

The beat tracker listens for attacks in the sound. Without a drummer the loudest attacks can be the consonants of a singer or a strummed off-beat. Of 694 songs without drums that Cycle 260 heard for training, the tracked beats fit neither the beats nor the eighths of 122 (18%): the tracker counted three where two are played, or lost the beat on the way. No later step can repair that. The notes PopEx heard in the same songs are cleaner. The same tracker, run on them, misses 32 songs (5%), and about half of those are songs whose published beats do not fit their notes.

## What changes

- Without usable drums, the beat is followed on the notes that were heard, by the same tracker. Low and long notes count more.
- That also holds for a tempo the musician sets.
- Drafts from before are marked out of date with the reason `free-bars`, whose text already says what to look for.

## Not in this change

- Recordings with drums, 6/8 or 12/8 that the musician chose, and a tune alone, whose beat already came from its notes.
- The analysis card keeps the tempo that was tracked in the sound.
