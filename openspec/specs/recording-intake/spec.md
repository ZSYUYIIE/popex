# recording-intake Specification

## Purpose

Lets a musician bring one specific recording version into PopEx, kept privately on their own machine, as analysis-quality audio for every later step.

## Requirements

### Requirement: Local file upload
The system SHALL accept an uploaded audio or video file (MP3, WAV, FLAC, M4A, AAC, OGG, MP4, MOV or WebM) as a new recording, keep the original file, and prepare a 44.1 kHz PCM `analysis.wav` from it.

#### Scenario: Upload a supported file
- **WHEN** the musician uploads a supported file through the page or `POST /api/uploads`
- **THEN** a recording is created, the source is retained under the job directory, and `analysis.wav` is prepared without any network access

#### Scenario: Unsupported or unreadable file
- **WHEN** the uploaded file is not a supported, decodable format
- **THEN** the recording reports a failed preparation with a musician-safe message and keeps no partial analysis audio

### Requirement: Supported link intake
The system SHALL accept a supported YouTube link for user-authorized use and prepare the same analysis audio from it.

#### Scenario: Add a supported link
- **WHEN** the musician submits a supported link with `POST /api/jobs`
- **THEN** the source is downloaded, retained and normalized as for an upload

#### Scenario: Unsupported link
- **WHEN** the link is not a supported platform URL
- **THEN** the request is rejected before anything is downloaded

### Requirement: Private, safe storage
The system SHALL keep every recording, artifact and correction in the local data directory and never expose local filesystem paths through the API.

#### Scenario: Artifact reads stay inside the job
- **WHEN** any file or artifact of a recording is requested
- **THEN** only validated, job-relative artifacts are served, and requests naming arbitrary paths, symlinks or other jobs' files are refused

### Requirement: Durable recording history
The system SHALL keep each recording's state in a local database, so that the steps it has completed survive restarts and later failures.

#### Scenario: Restart during processing
- **WHEN** the application restarts while a recording is being processed
- **THEN** the interrupted step is marked failed and can be retried, and the earlier completed steps and their artifacts remain available
