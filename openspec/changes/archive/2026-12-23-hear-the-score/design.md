## Where the sound is made

On the server, as a WAV file. The pages already have a player that seeks, stops at the end of a bar, repeats, follows the notation and marks the bar that plays. A file in the recording's time is one more source for it. A synthesizer in the browser would need a second player with its own clock for all of that.

## Time

The MIDI export has one tempo. The recording does not. Each note is placed between the saved start and end of its bar, with the same arithmetic for short bars and swing as the exports.

## Sound

Sines with a few overtones, one sound for each of tune, bass, chords and drum voice. A sound font would sound better, but adds a download or a dependency and a license, and suggests an instrument PopEx did not hear.

## Freshness

The file name is a digest of the notes, hits and bar times, so a stale file is never played. The address the page asks for carries the score's date and correction number, so the browser asks again after a correction.
