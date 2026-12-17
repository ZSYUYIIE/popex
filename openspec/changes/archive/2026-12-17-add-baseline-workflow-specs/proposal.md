# Proposal

## Why

Sixty-four cycles have built the defining workflow from the README's Product source of truth, but what PopEx promises a musician at each step lives only in README prose, PR bodies and tests. Without a behaviour contract per step, each cycle re-derives what "done" means. A gap in the complete workflow (select a recording, then review, correct and export a version-specific score) is then easy to miss. The musician asked for OpenSpec as the production level of rotation and decision making, so the current behaviour is recorded as baseline specs that later changes amend.

## What Changes

- Set up OpenSpec in the repository: `openspec/config.yaml` with project constraints, and the OpenSpec agent skills under `.agents/skills/`, linked from `.claude/skills/`.
- Record the behaviour PopEx has today as baseline specs, one capability per step of the defining workflow. This is descriptive only: no product code or behaviour changes.
- Add the OpenSpec cycle to AGENTS.md:
  - every later cycle starts as an OpenSpec change (proposal, spec deltas, design when needed, tasks);
  - it is implemented in the same pull request;
  - it is archived into `openspec/specs/` before merge.
- Record OpenSpec's MIT notice for the vendored skill files in `THIRD_PARTY_NOTICES.md`.

## Capabilities

### New Capabilities
- `recording-intake`: adding a recording (upload or supported link), safe retention and analysis-quality audio.
- `audio-analysis`: tempo, beats, key estimate, chroma and tuning per recording.
- `stem-separation`: optional, consented, local four-stem separation.
- `transcription`: raw pitched-note and percussion events, kept separate and unchanged.
- `chord-symbols`: chords heard in the audio and their placement on bars.
- `score-drafting`: bars, meter, rhythm, parts, drum part, key signature and sections of the saved draft score, and one-action drafting.
- `tablature`: guitar and bass fingering suggestions kept separate from pitch.
- `score-review`: reviewing the draft against the recording and correcting it without changing predictions.
- `score-export`: MusicXML, MIDI, JSON, per-part files, local notation and printing.
- `song-library`: songs, arrangements, recording versions and comparison.

### Modified Capabilities
(none: no specs exist yet)

## Impact

- New `openspec/` tree, `.agents/skills/openspec*`, and `.claude/skills/` links.
- AGENTS.md (workflow section) and THIRD_PARTY_NOTICES.md.
- No application code, API, schema or dependency changes. The OpenSpec CLI is a contributor tool run with `npx`, or installed outside the project, with telemetry off; it is never a runtime dependency.
