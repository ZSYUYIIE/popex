## ADDED Requirements

### Requirement: Older drafts say that another may be better
When an earlier version of PopEx heard the notes or wrote the score of a draft that is not out of date, the recording SHALL say beside "Draft it again" that PopEx has learned since, and that some songs change a lot and others hardly. It SHALL NOT call the draft out of date or put drafting before the notation. Drafting again SHALL then write the score anew and keep the corrections whose notes are still there.

#### Scenario: After an update
- **WHEN** PopEx is updated and a recording was drafted by the version before
- **THEN** its card leads with "Open notation" as before, and "PopEx has learned since this draft" stands beside "Draft it again"

#### Scenario: Only the writing changed
- **WHEN** the musician drafts again, and only the version that writes scores differs
- **THEN** the finished steps before it are reused, the score is written anew, and the hint is gone

#### Scenario: Out of date for another reason
- **WHEN** a choice changed, or the draft lacks something this version would write
- **THEN** it is marked as out of date, and the hint is not shown
