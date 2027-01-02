## ADDED Requirements
### Requirement: A nearly empty melody is filled
Where the melody of a full mix sounds for only a small part of the song, the transcription SHALL let less likely notes in step by step until it is long enough or a fixed limit is reached. Melodies that are long enough SHALL stay as they are.

#### Scenario: Another instrument sounds like the tune
- **WHEN** the notes of the tune are unlikely by themselves but likelier than all others
- **THEN** they are written as the melody

#### Scenario: A tune with rests
- **WHEN** the melody sounds for more than a third of the song
- **THEN** no note is added
