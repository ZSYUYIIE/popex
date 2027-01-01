# Design

- Rejected: following each part by itself. The bare tracker then still hears wrong tempi that later steps mend for whole songs, and every later step would have to learn about parts. One map of time serves them all, and stops already had one.
- The likeness of both sides over a logarithmic scale of delays needs no beat, so a wrongly tracked tempo does not matter. In 99 pieces at one tempo it found nothing, with a lead of 0.00; the first twelve joined pairs 0.25 or more, except one that changed by less than 4%.
- Taking a gradual change for one at once made 4 of 50 songs clearly worse. How exactly the stretched song repeats itself tells them apart: 38 of 38 gradual ones fit 1.10 times better in steps, 27 of 27 sudden ones at most 1.003 times.
- Stops are fitted after the stretch, since silences are measured against bars of one length.
- `silencesMade` in the working timing becomes `joinedBy`. It is never saved.
