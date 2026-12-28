## Why

A bass player opens the notation, chooses "Bass with TAB" and sees notes on the staff with no number below them. In 3 of 17 whole songs in the test set the bass goes below the E string: 5, 6 and 40 notes have no place in standard tuning. PopEx knows this and even knows the remedy ("In Drop D all of them would have one; choose it under Tablature"), but says it in the review notes at the foot of the page. The tuning is chosen on another page, inside the score's details, and the score then has to be drafted again there.

On the same line the page counts the doubtful notes of the whole song, whatever is shown: "440 notes" above a bass part that has a dozen of them.

## What Changes

- While a part with TAB is shown, the notation page has a **Tuning** choice beside **Part**. Choosing one writes the score again from what was heard and shows it.
- When notes of this TAB have no place on the strings, a line above the music says how many. If another tuning helps, it is named, and one press writes the TAB that way.
- If that fails, the page says why, and the score on it stays as it is.
- The count beside "Doubtful in grey" is that of the part and the bars on the page.

## Capabilities

### Modified Capabilities

- `tablature`: the tuning is chosen beside the TAB, and what is missing there is said there.
- `score-export`: the grey notes are counted for what is shown.

## Impact

`app/main.py` (`tabTunings` in the saved score's payload), `app/score_pipeline.py` (the search for a better tuning is shared), the notation page's script, style and template, tests and docs. No stored data changes, and the existing endpoints are used.
