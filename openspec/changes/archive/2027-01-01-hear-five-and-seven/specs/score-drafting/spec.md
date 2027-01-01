## ADDED Requirements

### Requirement: Five and seven beats per bar are heard with drums
Without a chosen time signature, a song with drums whose drums, bass and notes clearly repeat every five or seven beats, and after no other count as clearly, SHALL be written in 5/4 or 7/4. Where it repeats so every ten or fourteen tracked beats, it SHALL be written at half the tracked tempo, unless the musician set the tempo.

#### Scenario: A band plays in seven
- **WHEN** a song with drums in 7/4 is drafted without a chosen time signature
- **THEN** its bars hold seven beats and a review note says where the bar length comes from

#### Scenario: A slow song in five tracked in eighths
- **WHEN** a song in 5/4 at 60 beats per minute is tracked at 120
- **THEN** it is written in 5/4 at 60, and a review note names the tempo that was first counted

#### Scenario: The musician chose
- **WHEN** the musician chose 4/4 for such a song
- **THEN** it is written in 4/4 at the tracked tempo

### Requirement: Long odd bars start where the harmony changes
In 5/4 and 7/4, heard or chosen, bars SHALL start on the beat where the harmony changes once a bar, and a kick inside the bar SHALL NOT move them. A bar line that the musician set SHALL decide before that.

#### Scenario: A kick inside the bar
- **WHEN** the kick of a song in 5/4 is heard mostly on beat 3
- **THEN** its bars still start where the chords change
