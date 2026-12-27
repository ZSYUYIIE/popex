## ADDED Requirements

### Requirement: Drafts outlive an update
A draft that any earlier version of PopEx saved SHALL open, take corrections and export after an update. What the program calls a part, or which clef it would choose today, SHALL NOT make an earlier draft unreadable. This SHALL be tested with drafts that earlier versions really made.

#### Scenario: A draft from before a part was renamed
- **WHEN** a draft was saved while its melody part had another name, and PopEx is updated
- **THEN** the draft opens with its corrections, and can be exported

#### Scenario: A draft that cannot be read
- **WHEN** the file of a draft is damaged
- **THEN** the musician reads that the recording and the corrections are kept, and that drafting again makes a new score
