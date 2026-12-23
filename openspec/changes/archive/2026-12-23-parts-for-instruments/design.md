## Decisions

- **The copy that is exported moves, not the MusicXML.** Notes, key signatures and chords are moved in the export document. The exporter then spells and engraves them like any score, so accidentals follow the new key.
- **One interval per key.** All names move by the same step along the line of fifths, so a borrowed chord stays a borrowed chord. A signature that would need more than six sharps or flats takes its other name: B major becomes A flat for an alto saxophone, not G sharp.
- **MusicXML says how the instrument sounds** (`transpose`), so notation programs play it at the right pitch. An octave moved to suit the instrument is not in there: the line does sound an octave away, and the page says so.
- **Comfortable range.** Per instrument, the written range of an intermediate player. An octave is only moved when it brings at least 2% more of the notes into it; the nearest octave wins.
- **Only lines of one voice**: lead vocal, melody, bass line, and lines without a known role. An accompaniment on two staves and tablature stay as they are.

## Not in scope

Moving a whole song to another key for a singer. That is another arrangement than the recording.
