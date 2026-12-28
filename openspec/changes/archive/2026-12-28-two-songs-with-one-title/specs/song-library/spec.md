## ADDED Requirements

### Requirement: Two songs can share a title
When the title under which a recording is filed is in the library, the form SHALL ask which song is meant: each song of that name with its credits, or another one that is not in the library yet. The song with the same credits SHALL be suggested first. PopEx SHALL NOT create a second song of a name unless its credits tell it from the first. Where two songs share a title, lists SHALL name who they are by.

#### Scenario: Another artist's song of the same name
- **WHEN** the library has "Hello" by Ada Moss and the musician files "Hello" by Ben Hale as another one
- **THEN** the library has two songs called "Hello", and the recordings are not compared with each other

#### Scenario: A cover
- **WHEN** the musician leaves the choice at the song that is in the library
- **THEN** the recording becomes a version of that song, whoever plays it

#### Scenario: Nobody could tell them apart
- **WHEN** the musician adds another "Hello" without credits, or with the same ones
- **THEN** PopEx says that the song is in the library already and asks who the other one is by

#### Scenario: The next recording
- **WHEN** both songs are in the library and a recording is called "Ben Hale - Hello (Live)"
- **THEN** the song by Ben Hale is suggested
