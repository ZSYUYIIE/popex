# Design

- `POST /api/uploads` compares the received file with the saved source files of the same size, byte by byte, before it becomes a recording. No hash is stored, so recordings from before this change are known too.
- A match is refused with `409`, a sentence and the `jobId` of the recording. The field `again=true` skips the comparison.
- The page keeps such files chosen and sends `again` for them at the next press. If other files failed, only those stay chosen, so that trying them again adds no copies.
