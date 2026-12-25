# audio-analysis Specification

## Purpose

Measures each recording's timing and tonal baseline (tempo, beats, key estimate, chroma and tuning) so that bars, chords and keys can be built from evidence.

## Requirements

### Requirement: Deterministic analysis
The system SHALL analyse each prepared recording locally for tempo, beat times, tonal centre, chroma and tuning, and save the result as versioned analysis JSON.

#### Scenario: Analyse a recording
- **WHEN** analysis runs on a prepared recording
- **THEN** a versioned analysis artifact with tempo, beats, key estimate and tuning is saved, and the recording summary shows tempo and key

#### Scenario: Analysis of unusable audio
- **WHEN** the audio is silent or too short to analyse
- **THEN** analysis fails with a musician-safe message, and the prepared source stays available

### Requirement: Honest key baseline
The global key estimate SHALL cover major (Ionian) and minor (Aeolian) only, with a confidence; modal readings belong to the score's tonal context.

#### Scenario: Key confidence is reported
- **WHEN** analysis completes
- **THEN** the key estimate carries its confidence rather than being presented as certain

### Requirement: Long recordings fit on an ordinary computer
A recording of any length that PopEx accepts SHALL be analysed and drafted in stretches where a step allows it, so that the time grows with the length of the recording and the memory stays within an ordinary computer's. Working in stretches SHALL NOT change what is heard.

#### Scenario: A long recording
- **WHEN** a recording of 24 minutes is added on a computer with 8 GB of memory
- **THEN** its draft is finished, and PopEx is not stopped for want of memory

#### Scenario: The same result
- **WHEN** a recording is read in stretches
- **THEN** its beats, tempo, key, tuning, notes and chords are the same as when it is read as a whole
