## ADDED Requirements

### Requirement: Versions stand side by side in full
An open comparison SHALL take the width of the page, with columns of equal width for the versions. Two versions SHALL be seen whole on every screen that the page supports. Opening or closing a comparison SHALL NOT move the pressed button away from where it was pressed.

#### Scenario: Two versions on a laptop
- **WHEN** a musician opens the comparison of a song that shares its row with another song
- **THEN** both versions are seen whole, without scrolling sideways

#### Scenario: A song in the right column
- **WHEN** the song moves down a row to have the whole width
- **THEN** the button stays under the pointer, and pressing again closes the comparison
