## MODIFIED Requirements

### Requirement: Local file upload
The system SHALL accept an uploaded audio or video file (MP3, WAV, FLAC, AIFF, M4A, AAC, CAF, OGG, Opus, WMA, AMR, 3GP, MP4, MOV, WebM, MKV, AVI and their variants) as a new recording, keep the original file, and prepare a 44.1 kHz PCM `analysis.wav` from it.

#### Scenario: Upload a supported file
- **WHEN** the musician uploads a supported file through the page or `POST /api/uploads`
- **THEN** a recording is created, the source is retained under the job directory, and `analysis.wav` is prepared without any network access

#### Scenario: Unsupported or unreadable file
- **WHEN** the uploaded file is not a supported, decodable format
- **THEN** the recording reports a failed preparation with a musician-safe message and keeps no partial analysis audio

#### Scenario: A voice note from a phone
- **WHEN** a rehearsal comes as an `.opus`, `.amr` or `.3gp` file, or a mix as an `.aif` file
- **THEN** it is added as any other recording, on the page and through `POST /api/uploads`
