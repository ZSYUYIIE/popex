## ADDED Requirements

### Requirement: The bass part for other instruments
The musician SHALL be able to have the bass part written for another instrument, such as a double bass, a tuba or a bass clarinet, on the notation page, in print and as MusicXML. It SHALL then have its notes alone, without a TAB. The choice for the bass part SHALL be remembered apart from the one for other lines.

#### Scenario: A tuba player
- **WHEN** the musician shows the bass part and chooses Tuba
- **THEN** the part has one staff in the bass clef, without a TAB, and can be printed and downloaded

#### Scenario: Hammered on
- **WHEN** a bass note is hammered on to the next and the part is written for a cello
- **THEN** the two notes are slurred

#### Scenario: A saxophone for the melody
- **WHEN** the musician chose an alto saxophone for the melody and then shows the bass part
- **THEN** the bass part has its TAB
