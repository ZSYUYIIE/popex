# Demucs Linux CPU real-model end-to-end validation

## Purpose

This manual validation proves the merged PopEx product path, not only an isolated worker or runtime client. It installs the exact Linux CPU profile, starts the real FastAPI application with trusted local settings, observes `download_required`, sends the strict explicit-consent request `{"allowModelDownload": true}`, prepares the audited model, performs CPU inference on generated synthetic stereo PCM audio, publishes schema 3, and retrieves vocals, bass, drums, and other through the public details, preview, and download endpoints.

The workflow is intentionally `workflow_dispatch` only. Pushes and pull requests do not repeatedly download the checkpoint.

## Locked identity

- Profile: `linux-x86_64-cpu-cpython313`
- CPython: 3.13
- Worker protocol: 1
- Worker: `1.0.0`
- Demucs: `4.1.0`
- Torch: `2.13.0+cpu`
- Repository identity: `adefossez/HTDemucs`
- Revision: `bf35a81b663819a8255c8fefee17f9d812b786b5`
- Checkpoint: `955717e8.safetensors`
- Checkpoint size: `84025440` bytes
- SHA-256: `d9fa14133cfcc034a6758923bb3a8ca9f8dfd0b582134643bbf83f72c17576dd`

No fallback repository, mutable revision, legacy `.th`, alternate checkpoint, or relaxed hash is accepted.

## Validation path

The workflow:

1. installs the lightweight base package with Python 3.13;
2. runs the permanent offline contract tests;
3. creates isolated temporary runtime, cache, application-data, and safe-summary paths;
4. installs the exact profile with `scripts/install_demucs_linux_cpu.sh`;
5. invokes `scripts/validate_demucs_linux_real_model_e2e.py` with trusted absolute paths;
6. confirms passive startup remains download-only and creates no model before consent;
7. sends the exact Boolean `allowModelDownload` consent through FastAPI;
8. requires one audited preparation and one worker-backed separation;
9. validates completed SQLite state, schema 3 provenance, the physical checkpoint size/hash, and all four manifest-backed endpoints;
10. continues the defining workflow on the same job: re-runs the real audio analysis, starts **Draft the score** (which reuses the completed separation, without a second inference), and requires completed transcription and score, every score note on a separated stem line (`vocals`, `bass` or `other`, never a full-mix line), and non-empty MusicXML and MIDI downloads;
11. prints one path-free JSON summary with versions, revision/hash, stem durations/sizes, preparation/inference elapsed time, peak RSS, `draftStatus` and `draftLines`;
12. performs cleanup under `if: always()`.

## Privacy and artifact policy

The input is a deterministic four-second stereo 44.1 kHz PCM WAV generated from sine components and seeded transients. It contains no copyrighted or private recording.

The validation refuses untrusted relative, overlapping, symlinked, or nonempty roots. Runtime and model subprocesses receive the merged minimal environment. Hostile `HF_TOKEN` and `HUGGING_FACE_HUB_TOKEN` sentinel values are present in the workflow only to prove they do not appear in the product output. Hub implicit-token use and telemetry are disabled.

No workflow artifact is uploaded. The runtime, checkpoint cache, source WAV, generated stems, SQLite database, summary file, and machine paths remain temporary. The final cleanup removes all of them even after failure.

## Safe failure evidence

The validator never prints raw exceptions, tracebacks, URLs, tokens, or local paths. A failure emits a classified JSON object containing only a phase, stable validation code, and—when the merged runtime client supplied it—safe runtime/worker/exit codes. If exact model-host access, checkpoint verification, or inference fails, the PR must remain blocked rather than substituting fake inference.

## Local static validation

The entry point is importable on Windows, but real inference remains restricted
to the locked Linux x86-64 CPython 3.13 profile. With the approved profile
argument, unsupported hosts exit with status 2 and the path-free
`UNSUPPORTED_VALIDATION_PLATFORM` JSON before inspecting trusted paths,
starting the application/runtime, or preparing a model. This is a refusal,
not evidence that Windows inference has succeeded.

Linux RSS telemetry imports `resource` only when a successful validation
measures usage. Missing or unavailable telemetry remains `null`; it does not
invent a memory measurement or relax any profile, consent or checkpoint check.
Permanent tests cover a missing `resource` module, the no-side-effect platform
boundary, RSS units, and the actual Windows CLI refusal. Symlink attack tests
still require actual symlink privileges and retain their existing explicit
unavailable-fixture skip.

The permanent tests are offline and do not download or import the optional runtime:

```bash
pytest tests/test_demucs_linux_real_model_e2e.py
pytest
python -m compileall -q app tests scripts/validate_demucs_linux_real_model_e2e.py
node --check app/static/app.js
```

## Final workflow evidence

The workflow has been dispatched and has passed:

- run `45782110356` on `c366202` (2026-11-26): separation only;
- run `50979306943` on main `d505e56` (2026-12-22): separation only. Inference took 4.223 s, preparation 1.517 s, and peak RSS was 1138.1 MiB. The checkpoint matched 84025440 bytes and SHA-256 `d9fa14133cfcc034a6758923bb3a8ca9f8dfd0b582134643bbf83f72c17576dd`, and the four distinct 4.0 s stems were `vocals`, `bass`, `drums` and `other`;
- run `50979774202` on `87eedfa` (2026-12-22, branch `agent/cycle78-stems-draft-e2e`): separation and then drafting from the stems. It reported `draftStatus` `completed` and `draftLines` `["bass", "other", "vocals"]`: the score was built only from the real Demucs stems, and its MusicXML and MIDI downloads were non-empty. Inference took 5.781 s and peak RSS was 1121.0 MiB.

Every run finished its cleanup step; no model, stem, or summary file was uploaded or committed.
