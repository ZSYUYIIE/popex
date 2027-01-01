## MODIFIED Requirements
### Requirement: Chords export as structured harmony
Chord symbols SHALL export as MusicXML harmony (root, kind, printed text, slash bass) placed where they sound in the bar. Alterations, added notes, suspended sevenths and left out notes SHALL be exported as degrees, with the name printed as typed. A symbol the strict parser does not understand in full SHALL be exported unchanged as words.

#### Scenario: Unknown chord text
- **WHEN** a musician enters a chord such as `Cmaj7 ad lib`
- **THEN** the MusicXML keeps it exactly as words above the bar instead of guessing a kind

#### Scenario: An altered chord
- **WHEN** a musician enters `F#7(b9,#11)/A#`
- **THEN** the MusicXML has a dominant chord on F sharp over A sharp with an added lowered 9 and raised 11, and the sheet shows the name as typed
