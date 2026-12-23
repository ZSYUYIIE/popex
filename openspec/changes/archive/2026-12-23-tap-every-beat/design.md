## Decisions

- **The musician's count is the truth, their hand is not.** Every tap is one beat, however long the player waited. Its place comes from the recording: the taps are first moved back by their common delay (up to 0.3 s), then each goes to the strongest attack within 0.12 s. Where nothing plays, the tap stays where it was.
- **A held note or a pause in tapping.** Up to four and a half usual beats without a tap are one held beat. Longer than that, nobody tapped, and the beats between are filled in evenly.
- **The grid takes the beats as they are.** No gap filling, smoothing or shift by onsets: those correct a tracker, and would undo what the musician tapped. Only where the curve the grid uses for tracked beats lies within 10 ms of all taps (root mean square) is it used: on 36 known performances it was then nearer to the true beats, and farther everywhere else.
- **The first tap is beat 1.** It takes the place of a bar line set earlier. Moving bar lines and marking shorter bars afterwards still works.
- **The last word counts.** Taps clear a set tempo and older bar line choices; setting a tempo clears the taps.
- **6/8 and 12/8** are tapped as they are counted, in dotted quarters, and a score written in them keeps its time signature.
- **Tapping happens in the review player**, which stays on screen while the list of recordings is redrawn. The press counts, not the release. The line that counts the taps stands above the pad, so that it cannot push the pad away under the finger.

## Alternatives

- Tapping only beat 1 of each bar is less work, but the beats inside a bar stretch as well, and rhythms are read from them.
- Following the tempo between a few tapped beats would need the tracker that loses the count.
