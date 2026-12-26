## ADDED Requirements

### Requirement: A recording without sound is named as such
When a recording holds no sound, or hardly any, its card SHALL say so and what to check, also after PopEx was started again. It SHALL NOT offer to draft the score again or list steps that wait. A recording whose analysis failed for another reason SHALL keep its second try.

#### Scenario: A muted input
- **WHEN** a musician adds a recording that is silent throughout
- **THEN** the card says that PopEx hears no sound in it and to check the file and the input, without a button to draft

#### Scenario: An analysis that was interrupted
- **WHEN** the analysis of a recording with sound was interrupted
- **THEN** the score can be drafted, which repeats the analysis first
