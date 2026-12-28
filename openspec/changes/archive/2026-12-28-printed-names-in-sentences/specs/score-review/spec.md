## MODIFIED Requirements

### Requirement: Names have flats and sharps
Names of notes, chords, keys and tunings SHALL be shown with the signs ♭ and ♯ on every page, in sentences too. A field that is typed into SHALL show what a keyboard can type, and SHALL accept both ways of writing. Saved scores and files SHALL NOT change because of it. A note SHALL have the same name on its label, on its buttons and in messages.

#### Scenario: The same chord on two pages
- **WHEN** a bar has the chord Bb7
- **THEN** the piano roll, the table of bars, the comparison and the notation page all show B♭7

#### Scenario: Writing a chord
- **WHEN** the musician opens that chord to change it
- **THEN** the field holds "Bb7", and "Bbm7" as well as "B♭m7" can be saved

#### Scenario: A song with flats
- **WHEN** a note of a song in B flat major is labelled B♭3
- **THEN** its buttons and the message after a change also use flats

#### Scenario: A sentence about the key
- **WHEN** a saved draft notes that the key is probably Ab major, or names a tuning in half steps down
- **THEN** the review and the notation page write A♭ major and E♭ A♭ D♭ G♭, and leave ordinary words alone
