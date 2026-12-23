## ADDED Requirements

### Requirement: A finished recording opens with its score
Once a draft score is saved, the recording SHALL lead with what the score is: its key and how sure it is, its tempo, its time signature and its number of bars. Opening the notation SHALL be the main action, with the downloads beside it. The finished steps and drafting again SHALL be reachable in one step but closed. When the score is out of date, the recording SHALL say so and drafting again SHALL be the main action.

#### Scenario: The draft is ready
- **WHEN** a draft finishes
- **THEN** the card shows the key, tempo, time signature and number of bars, and the first button opens the notation

#### Scenario: The score is out of date
- **WHEN** the musician changes the tempo of a finished score
- **THEN** the card says that the score is out of date, the first button drafts it again, and the notation and downloads stay available

#### Scenario: A draft runs or fails
- **WHEN** a draft is running or has stopped at a step
- **THEN** its steps are shown without opening anything

#### Scenario: Nothing is named that was not found
- **WHEN** no scale stands out
- **THEN** the key is shown as not named

#### Scenario: The keyboard keeps its place
- **WHEN** a draft runs and the page updates itself while a button, link or closed part has the focus
- **THEN** the same control has the focus afterwards
