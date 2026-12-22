## 1. Range check

- [x] 1.1 Add `app/instrument_ranges.py` with line ranges, flags, octave suggestions and review warnings
- [x] 1.2 Add `rangeChecks` and its warnings to the saved-score payload, with per-note flags only when measures are included

## 2. Review page

- [x] 2.1 Show the Instrument ranges summary in the score panel
- [x] 2.2 Mark flagged notes in the measure review, with "try X" while reviewing and a Use X pitch-correction button while editing

## 3. Verification

- [x] 3.1 Unit and frontend tests (`tests/test_instrument_ranges.py`)
- [x] 3.2 Browser check: raise a bass note out of range in edit mode, see the flag, use the suggestion, undo
- [x] 3.3 README status and Next planned cycle updated
