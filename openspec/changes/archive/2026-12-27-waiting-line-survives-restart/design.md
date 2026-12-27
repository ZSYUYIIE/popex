# Design

- `jobs.draft_waiting` says that a draft waits: `draft`, or `draft-with-model` when the separation model may be downloaded for it. It is set before the draft gets its place and removed when its turn comes, before the first step. A draft that stops PopEx is therefore not started again.
- An uploaded file whose status and preparation are both `processing` and whose source file name is stored goes back to `queued`. FFmpeg writes the copy from the start, so a half-written one does no harm.
- All places are given before the first draft starts, in one thread; files are made ready in another. Neither holds up the start of the server.
