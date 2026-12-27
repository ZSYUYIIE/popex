## ADDED Requirements

### Requirement: A long list of corrections is no dead end
A score SHALL hold 10,000 corrections. When it is full, a further one SHALL be refused with a sentence that names what to press, and nothing SHALL be lost. Undo and "Reset to prediction" SHALL always work, and after a reset there SHALL be room again.

#### Scenario: The list is full
- **WHEN** a score holds as many corrections as it can and the musician makes another
- **THEN** the page says that no more can be kept and names "Undo" and "Reset to prediction"

#### Scenario: Starting over
- **WHEN** the musician resets a score whose list is full, and then corrects a note
- **THEN** both work, and until that correction the reset can be undone
