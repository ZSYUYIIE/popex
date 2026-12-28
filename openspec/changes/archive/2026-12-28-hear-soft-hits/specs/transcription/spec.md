## ADDED Requirements

### Requirement: Soft hits under a full band are heard
Drum hits SHALL be looked for in the recording without its lasting tones, and what kind of drum a hit is SHALL be judged both there and in the whole recording. A hit SHALL only be written where one was heard. A recording without drums SHALL still get no drum part.

#### Scenario: A soft kick under a band
- **WHEN** a kick is struck softly while a guitar, a bass and a voice sound on
- **THEN** its onset is heard, and it is written when it sounds like a kick

#### Scenario: A band without a drummer
- **WHEN** a recording holds instruments and a voice but no drums
- **THEN** no drums are written
