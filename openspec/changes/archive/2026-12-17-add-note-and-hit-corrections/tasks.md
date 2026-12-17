# Tasks

## 1. Corrections

- [x] 1.1 Validate `add_note` (measureIndex, beat in quarter steps, durationBeats in quarter steps, midiNote, line) and `add_hit` (measureIndex, beat in half steps, broadVoice) (verify: validation unit tests)
- [x] 1.2 Apply them onto the corrected copy with stable identities, provenance fields, tablature fingering and the same refusals as timing corrections; list them in the review report (verify: tests that corrected documents validate and that later corrections can target added notes)

## 2. Interface

- [x] 2.1 Add **Add note** and **Add drum hit** controls per bar in edit mode, with a line choice, pitch name, beat and length; show added events as "added" (verify: frontend test of the rendered controls and the sent operation)
- [x] 2.2 Update README (status and known limitations) (verify: the limitation no longer says notes and hits cannot be added)

## 3. Verification

- [x] 3.1 Run pytest, compileall, node --check and the MusicXML schema checks (verify: all pass)
- [x] 3.2 Browser walkthrough: add a note and a drum hit on a drafted recording, check the corrected MusicXML and MIDI, undo (verify: the walkthrough script reports the added events and no page errors)

## Workflow follow-up

- Archive with `openspec archive add-note-and-hit-corrections --yes` before the pull request is marked ready.
