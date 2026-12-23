## Decisions

- **Measure the tone where the note is.** For every note: the levels of its first eight harmonics, how far it has faded by the third quarter and by the end, where it is loudest, how much its pitch wavers and how far it lies from the note. Other instruments on the same harmonics blur these numbers, but over a song the voice still stands out.
- **Compare with the song itself.** No table of what a voice or a guitar sounds like. The first look guesses which notes are the tune; the second asks how much each note sounds like those, and like the rest. So a flute melody is found the same way as a sung one.
- **Same method, same trees.** The likeliest line, the candidates and the signs of `melody-line-v1` stay. The trees are twice as many (300 per look).
- **Sung training songs.** A sampled lead holds one tone and starts on the pitch. A singer slides, wavers and changes vowels. Two tunes in five are sung by a made-up singer (`scripts/made_up_singer.py`): harmonics under the resonances of seven vowels. Without them the gain on sung songs is about a third as large. One tune in five is played on the instrument of the chords: without those, a piano rag lost 35 points, because its tune has no tone of its own.

## Alternatives

- Separating the voice first would solve more, and is what the optional stem separation does. This is for a recording without it.
- A third look, with the chances of the second, gained nothing.
