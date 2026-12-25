## Why

A voice, a choir or a string often begins softly, waits a moment and then swells. PopEx moved the start of such a note to where it rises the most, which is 50 to 120 ms after it begins to sound. In 40 pop songs mixed as a band is, about one melody note in ten that was heard was written that late, and in one song with a choir every second one. For some notes the note model alone was nearer.

## What Changes

- From the moment a note rises the most, PopEx goes back to where that rise begins. The search reaches 150 ms back and never past the softest moment before the attack.
- Drafts made before stay as they are. Drafting again uses the new rule.

## Impact

- Specs: transcription
- Code: `app/note_model.py`; `stem-notes-onset-v35`
