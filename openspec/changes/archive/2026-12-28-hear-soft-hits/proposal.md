## Why

A drum hit is only written where PopEx hears an onset. Under a full band many soft kicks and snares are not even heard as onsets, so no later step can name them. In ten songs with real drummers, 63% of the kicks and 53% of the snares had an onset within 40 ms.

The onsets are looked for in the whole recording, where guitars, voices and bass move all the time. Notes last and hits do not. In what is left of the same recordings without their lasting tones, 71% of the kicks and 64% of the snares have an onset, at about as many onsets in all; with a lower limit it is 81 and 71%.

## What Changes

- Onsets are looked for in the recording without its lasting tones, with a lower limit.
- Each onset is described there as well as in the whole recording.
- The trees that name the drums, and those for phone recordings and halls, learn from these onsets. The clips they learn from stay the same.
- The trees for phone recordings are believed only where a drum part is clear to them, since they now hear more in clean songs too.

## Capabilities

### Modified Capabilities

- `transcription`: soft hits under a full band are heard.

## Impact

`app/drum_voices.py`, two model files under new names, versions, tests, docs, `THIRD_PARTY_NOTICES.md` (new file names, same sources). About one second more of one core per minute of music. No new dependency and no new endpoint. Existing drafts stay; a new draft hears a song anew.
