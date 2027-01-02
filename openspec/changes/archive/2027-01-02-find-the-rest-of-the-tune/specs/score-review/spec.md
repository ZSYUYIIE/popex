## ADDED Requirements

### Requirement: One phrase shows the rest of the melody
For a draft of the whole mix the musician SHALL be able to choose the notes of one phrase and have PopEx put them and the rest of the tune in the melody by how they sound. Notes the musician wrote or moved SHALL stay in their line. The change SHALL be one step that one undo takes back, the log SHALL tell PopEx's moves from the musician's, and the prediction SHALL stay as it was. The page SHALL say how many notes went in and out.

#### Scenario: The draft followed the wrong instrument
- **WHEN** the melody of a draft is the vibraphone, and the musician chooses two bars of the flute and presses "Find the rest of the melody"
- **THEN** most of the flute's notes are in the melody, those of the vibraphone are in the accompaniment, and one "Undo" puts all of them back

#### Scenario: A note the musician has moved
- **WHEN** the musician put a note in the accompaniment before
- **THEN** it stays there, whatever it sounds like

#### Scenario: A phrase that shows too little
- **WHEN** fewer than four notes are chosen, or fewer than four others sound between them
- **THEN** nothing changes and PopEx says what to choose
