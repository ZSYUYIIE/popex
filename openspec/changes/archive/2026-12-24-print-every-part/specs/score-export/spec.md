## ADDED Requirements

### Requirement: A sheet for every player from one press
A score with two or more parts SHALL offer to print all of them at once, for the bars that are shown and on the chosen paper. Each part SHALL start on a page of its own, under the title of the song and the name of the part. When a part cannot be laid out, or the score changes meanwhile, nothing SHALL be printed and a message SHALL say so.

#### Scenario: Before a rehearsal
- **WHEN** a score has a melody, an accompaniment, a bass and a drum part and the musician chooses "Print every part"
- **THEN** one print dialog opens with four titled sheets, and "Save as PDF" keeps them in one file

#### Scenario: A clarinet plays the melody
- **WHEN** the melody is shown written for clarinet and every part is printed
- **THEN** the melody is printed for clarinet and says so, and the other parts are as they sound

#### Scenario: A score with a single part
- **WHEN** the score has only one part
- **THEN** only "Print or save as PDF" is offered
