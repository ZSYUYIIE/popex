# song-library Specification

## Purpose

Keeps different recordings of the same song apart but together: files them under a song and an arrangement, and compares the versions side by side.

## Requirements

### Requirement: Song, arrangement and version
Recordings SHALL be filed privately as Composition, then Arrangement, then Recording version, with a version label and kind (studio, live, acoustic, concert, cover, remix, radio edit, other). The library SHALL suggest the song from the recording's name.

#### Scenario: File a live version
- **WHEN** the musician files a recording named "Song – Live at X"
- **THEN** it is suggested under the song "Song" with the kind live, and it keeps its own analysis and score

### Requirement: Versions are never merged
Each version's analysis, transcription and score SHALL stay separate, and a comparison SHALL be built from each version's own artifacts.

#### Scenario: Compare two versions
- **WHEN** the musician compares a studio and a live version
- **THEN** the comparison lists each version's tempo, key, meter, bars, chords unique to it and section sequence, without merging their parts
