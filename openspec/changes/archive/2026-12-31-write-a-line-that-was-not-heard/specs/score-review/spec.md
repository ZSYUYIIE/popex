## MODIFIED Requirements

### Requirement: Add missing notes
A correction SHALL add a note to a line of the score, at a bar and beat on a quarter-beat step, with a pitch and a length. The note is marked as added by the musician, has a stable identity that later corrections can target, and is fingered when its line has tablature.

#### Scenario: Add a missing bass note
- **WHEN** the musician adds E2 on beat 3 of bar 5 to the bass line, lasting one beat
- **THEN** the corrected score and its MusicXML and MIDI contain that note with a tablature position, and the original view does not

#### Scenario: Correct an added note
- **WHEN** the musician changes the pitch of a note they added, or deletes it
- **THEN** the change applies to that note, and undo restores the previous state

#### Scenario: Line or position not in the score
- **WHEN** an added note names a line that this kind of draft does not have, a bar beyond the score, or a beat that is not on a quarter-beat step
- **THEN** the correction is refused with a reason and nothing changes

### Requirement: Notes can be moved between lines
While editing, the musician SHALL be able to move a note to another line of the score with one choice, and into the melody or out of it with one press or key. The lines SHALL have the same names wherever they are named. The note SHALL keep its pitch, time and evidence. In a line with tablature it SHALL be fingered on a string that is not sounding then, or be marked as unplayable or out of reach. The move SHALL be undoable, and the note SHALL say which line it was in.

#### Scenario: A melody note among the chords
- **WHEN** a note of the tune is written in the accompaniment and the musician chooses the melody for it
- **THEN** the notation, MusicXML and MIDI show it in the melody at the same time and pitch, and undo brings it back

#### Scenario: Into the bass line
- **WHEN** a note is moved to a bass line with tablature while another bass note is held
- **THEN** it gets a string that is free, or is marked when there is none

#### Scenario: Many notes of the tune, one after the other
- **WHEN** the musician walks through the notes with the arrow keys and presses "M" on each that belongs to the tune
- **THEN** each is in the melody at once and stays chosen, and a second press takes it out again

#### Scenario: Nowhere to go
- **WHEN** the only line of a score is one voice alone, which is the melody
- **THEN** no such button is shown, and the key says that there is no other line

## ADDED Requirements

### Requirement: A line that was not heard can be written
When a note is added or moved, the page SHALL offer the lines the score has and, marked as new, those its kind of draft can have: melody, bass and accompaniment for a full mix, lead vocal, bass and accompaniment for separated stems. The first note SHALL open the line as a part of its own in the notation and every download. A melody SHALL NOT be offered beside the line of one voice alone, which is the melody.

#### Scenario: No bass was heard
- **WHEN** a draft of a full mix has no bass line and the musician adds E2 to the new bass line
- **THEN** the score has a bass part with standard notation and tablature that holds the note, and "Undo" takes the part away again

#### Scenario: The tune is among the chords
- **WHEN** a draft has no melody and the musician presses `M` on a note of the accompaniment
- **THEN** the note is in the melody, and the notes that follow can be taken there in the same way

#### Scenario: Separated stems
- **WHEN** a score from separated stems has no lead vocal
- **THEN** the lead vocal is offered as a new line, and the lines of a full mix are not
