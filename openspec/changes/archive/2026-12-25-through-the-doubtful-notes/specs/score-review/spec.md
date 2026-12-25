## ADDED Requirements

### Requirement: The musician goes through the doubtful notes
The piano roll SHALL lead from one doubtful note to the next, in the order of the music and over all bars, and SHALL say how many are left. A doubtful note SHALL offer to play its bar, to say that it is right and to delete it before anything else, and once it is settled the next one SHALL be chosen. That a note is right SHALL be kept as a correction that changes nothing but the mark and that can be undone. Every step SHALL work with a press and with the keyboard.

#### Scenario: One note after the other
- **WHEN** the musician presses "Check the doubtful notes", listens, and presses "It is right"
- **THEN** the note is not doubtful any more, the next doubtful note is chosen and sounds, and the page says how many are left

#### Scenario: A wrong note
- **WHEN** the musician deletes a doubtful note
- **THEN** the next doubtful note is chosen, and "Undo" brings the deleted one back with its mark

#### Scenario: From the last to the first
- **WHEN** no doubtful note follows the chosen one and earlier ones are left
- **THEN** the search goes on from the start of the song

#### Scenario: Names
- **WHEN** a B flat is chosen in a song with two flats
- **THEN** the panel and its messages call it "Bb", as the score does
