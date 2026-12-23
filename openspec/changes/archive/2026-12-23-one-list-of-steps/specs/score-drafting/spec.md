## MODIFIED Requirements

### Requirement: One-action drafting
**Draft the score** SHALL run the remaining steps in order (separation when set up and allowed, transcription, interpretation, harmony, score), reuse steps that are already current, and show each step's progress. Optional steps may be skipped, each with a stated reason.

#### Scenario: Draft a new recording
- **WHEN** a recording is added
- **THEN** drafting starts straight away and ends with a saved draft score, or with a failed step that can be retried while earlier results remain

#### Scenario: Draft again after a change
- **WHEN** the musician drafts again after changing a choice (time signature or tablature line)
- **THEN** only the steps affected by that choice run again

#### Scenario: One list of steps
- **WHEN** a new recording is being worked on
- **THEN** one list shows every step from getting the audio ready to writing the score, the badge of the recording uses the words of the step at work, and no message names a tool

#### Scenario: Nothing to review yet
- **WHEN** the first draft of a recording is still being made
- **THEN** no review is offered until the score is there
