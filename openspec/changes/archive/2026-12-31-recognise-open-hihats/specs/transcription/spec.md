## ADDED Requirements

### Requirement: Open hi-hats are told from cymbals and closed hi-hats
A hi-hat or cymbal that clearly rings like an open hi-hat SHALL be saved as an open hi-hat, judged by how it rings until the next stroke and by the other hi-hats and cymbals of the same recording. Where this is not clear, the closed hi-hat or cymbal SHALL stay.

#### Scenario: The last eighth of the bar
- **WHEN** a drummer plays closed hi-hats in eighths and opens the hi-hat on the last one of every bar, until the next stroke closes it
- **THEN** most of these are written as open hi-hats, and the others as closed ones

#### Scenario: A hi-hat that is never opened
- **WHEN** the hi-hat stays closed all through a song
- **THEN** no or hardly any open hi-hat is written

#### Scenario: A phone recording
- **WHEN** the drums of a recording sound far away or dull
- **THEN** its hi-hats and cymbals keep the broad voices that they had

#### Scenario: Too few to compare
- **WHEN** a recording holds only a few hi-hats and cymbals
- **THEN** none of them is written as an open hi-hat

### Requirement: Naming open hi-hats changes nothing else
Telling open hi-hats apart SHALL NOT add, remove or move a hit, change its confidence, or change a kick, snare or tom.

#### Scenario: The other drums
- **WHEN** a song is heard with and without this judgement
- **THEN** both hold the same hits at the same times with the same confidence, and only closed hi-hats and cymbals have become open hi-hats

#### Scenario: The judgement cannot be made
- **WHEN** the judgement fails
- **THEN** the drum part is still written with its broad voices
