## ADDED Requirements

### Requirement: The strings are chosen beside the TAB
While a part with TAB is shown, the notation page SHALL offer the tunings of its instrument. Choosing one SHALL write the score again with that tuning, keep every other choice and show the result. When notes of the part have no place on the strings, the page SHALL say how many above the music and, when another tuning has a place for them, SHALL name it and offer to use it with one press. If writing fails, it SHALL say why and leave the score as it is.

#### Scenario: Low D on a bass in standard tuning
- **WHEN** the bass part has 40 notes below the E string and is shown
- **THEN** the page says that 40 notes have no place on these strings and that in Drop D all of them have one
- **AND** one press writes the TAB for Drop D, after which every note has a number and the line is gone

#### Scenario: A part without strings
- **WHEN** the melody or the full score is shown
- **THEN** no tuning is offered

#### Scenario: Another step is running
- **WHEN** the score cannot be written now
- **THEN** the page says so, and the tuning on the page is again the one the TAB is written for
