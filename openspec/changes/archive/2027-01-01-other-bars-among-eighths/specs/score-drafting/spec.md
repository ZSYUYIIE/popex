## ADDED Requirements
### Requirement: A song in 7/8 or 5/8 can have bars of another length
In a score in 7/8 or 5/8 the musician SHALL be able to give a bar any other length in eighths, from one beat to a quarter more than the other bars. Drafting again SHALL keep the side called right and place the bars on the other side by that length. The score SHALL keep its time signature, and the sheet and the exports SHALL print the other one at that bar. Only bars that the musician marked SHALL be listed and named in a review note.

#### Scenario: One bar of 4/4 in a song in 7/8
- **WHEN** the musician gives bar 9 of a song in 7/8 four beats, with the bars before it right, and drafts again
- **THEN** bar 9 is written in 4/4, bar 10 returns to 7/8 an eighth later than before, and the score is still named 7/8

#### Scenario: A second bar
- **WHEN** another bar after it is marked as 9/8 and the song is drafted again
- **THEN** both bars have their own length

#### Scenario: Nothing marked
- **WHEN** a song is heard in 7/8
- **THEN** no bar is listed as shorter
