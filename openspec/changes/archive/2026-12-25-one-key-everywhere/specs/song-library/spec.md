## ADDED Requirements

### Requirement: Versions show the key of their score
The library and the comparison SHALL say the key of a version as its card does: by name when it is clear, otherwise by its sharps or flats, or that no key is clear. A key the musician chose and a change of key SHALL be said in the comparison. The first estimate SHALL be shown only for a version without a score, and marked as rough.

#### Scenario: The home note is not sure
- **WHEN** a score has five sharps, its home note is unsure, and the first estimate was F# major
- **THEN** the library and the comparison say "5 sharps" and do not mention F# major

#### Scenario: No score yet
- **WHEN** a recording is analysed but not drafted
- **THEN** its key is shown as a rough estimate

#### Scenario: Scores saved earlier
- **WHEN** the app starts with a score whose key in words was not recorded
- **THEN** the key is read from the score, and the recording does not count as changed
