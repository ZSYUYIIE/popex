## MODIFIED Requirements

### Requirement: The melody of a full mix is the likeliest tune
Without separated stems, the melody line SHALL hold the notes that are together the likeliest tune, judged by loudness, length, attack, register, movement and how much they sound like one voice or instrument all through the song, and not simply the highest ones. Where too few notes are heard to compare, it SHALL keep the highest. Notes that are not picked SHALL stay among the chords.

#### Scenario: A voice under a busy piano
- **WHEN** a song has a held voice and a softer piano that also plays above it
- **THEN** the melody line has the voice, and the piano's notes are among the chords

#### Scenario: A riff as loud as the voice
- **WHEN** a guitar plays as loud and as high as the voice, with a tone of its own
- **THEN** the melody line mostly holds the notes that sound like the voice

#### Scenario: Only a few notes
- **WHEN** a recording has fewer than 24 notes that could be the melody
- **THEN** the highest note at each moment is the melody

#### Scenario: Older drafts are flagged
- **WHEN** a score of a full mix was built from `stem-notes-onset-v10` or earlier
- **THEN** it is marked out of date with the reason `mix-melody` and stays readable

#### Scenario: Drafts from before the tone counted
- **WHEN** a score of a full mix was built from `stem-notes-onset-v14` or earlier, and no older reason applies
- **THEN** it is marked out of date with the reason `melody-tone` and stays readable

#### Scenario: A tune beside a loud band
- **WHEN** chords, bass and drums are about as loud as the tune
- **THEN** the melody line is judged by what a tune looks like in such a mix, not only by standing out from a soft band

#### Scenario: A tune in a finished recording
- **WHEN** the parts went through amplifiers and rooms and the whole is compressed, so that the tune stands out less
- **THEN** the melody line is judged by what a tune looks like in such a recording as well
