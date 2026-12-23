## Why

While PopEx works on a new recording, one card speaks three languages. The badge says "Transcribing audio" or "Inferring harmony" while the list of steps says "Detecting notes and drum hits" or "Listening for chords". Two boxes repeat "Source preparation: Ready" and "Audio analysis: Ready" until the end. A message reads "Inspecting source media with ffprobe." Below it, "Review and correct" opens onto nothing.

## What Changes

- One list holds every step from the file to the score, with "Getting the audio ready" and "Finding the beat and key" first. The two boxes are gone.
- The badge uses the words of the step that is at work.
- Messages while the audio is made ready are in a musician's words and name no tools.
- "Review and correct" appears once there is a score to review. Without a score, a recording that stopped offers "Every step and its files".
- A file name that is the title already, and a length that is not known yet, are left out.

## Impact

- Specs: `score-drafting`.
- Code: `app/static/app.js`, `app/static/styles.css`, `app/media.py`, `app/draft_chain.py`. The API keeps its fields and stage names.
