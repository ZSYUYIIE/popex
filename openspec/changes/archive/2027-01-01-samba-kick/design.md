# Design
- One function finds the pattern after every pulse (samba) and after every other one (bossa nova). It takes the place of the bossa nova check in `app/groove_bars.py`, with the same limits.
- The beats are moved before the bars are looked for, so everything after that works on the right beats.
- A samba at 200 in cut time and one at 100 in 2/4 are the same music. The tempo that was followed stays.
- Only the draft's own timing changes. Tapped beats and a tempo the musician set never come here.
