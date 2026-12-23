# Bars without drums

A pianist slows down before a cadence and hurries afterwards. A beat tracker that follows the music loses a beat there or counts one twice, and every bar line counted from it is off from then on. In music without drums, PopEx therefore looks for the start of every bar anew (`app/bar_path.py`, model `bar-starts-v1`). Until `beat-grid-v9` it chose one place in the bar for the whole recording.

## How it works

1. **Clues at every pulse.** How far the harmony moves over one, two and four pulses, whether a low note starts and how long it lasts, how long the highest note lasts, and how much is struck (`app/metre_from_notes.py`). A pulse is one beat of the tracker, which may be an eighth note.
2. **A chance for every pulse.** Small decision trees compare each clue with the pulses before and after it and say how likely a bar starts there.
3. **One path.** The bars are the likeliest chain of starts, all two, three, four, six or eight pulses long. Now and then a bar may be a pulse shorter or longer, at a price: that is where the tracker slipped. Bars of about two seconds are preferred to very short or long ones.
4. **Beats.** A bar where the tracker slipped is divided evenly into its beats. When the pulses turn out to be eighths, every other one is dropped. Six eighths grouped in threes are written in 6/8.

## What you decide comes first

- A time signature you choose keeps its beats per bar.
- A tempo you set is never halved. Your counted beats still get their bar lines from the notes.
- A bar line you set is kept, and the bars around it follow.
- A recording with at least eight drum hits is not touched by any of this.

## What the score says

The score names the notes as the source of its bars (`meterSource: notes`), asks you to check them, and says in how many bars the beat was lost or counted twice (`slippedBars`). The bar start is called confirmed only when the chance of these bar lines is at least 75%. On a third of the songs, kept out of the training, such bar lines were right 94% of the time when the bars had the right length. The length is the harder question: without a tempo to go by it was right for 58% of these passages, and most others got bars half or twice as long, so the score always asks you to check it.

## The model

`app/models/bar-starts-v1.json` holds the trees as plain numbers (129 KB). `scripts/train_bar_starts.py` makes it from 2,020 passages of the OpenScore Lieder Corpus (CC0). The notes are loosened, thinned and given false overtones the way a transcription is, and in half of the passages the pulse slips as a tracker's does. The ten songs PopEx is tested on are left out.

## Accuracy

Drafted bar lines that are right, and printed bar lines that are found, in percent (within 0.1 seconds of the published sheet):

| Music | `beat-grid-v9` | `beat-grid-v10` |
| --- | --- | --- |
| 12 piano pieces, played freely | 35 and 38 | 49 and 58 |
| 10 art songs, voice and piano, steady tempo | 77 and 63 | 78 and 75 |
| 14 popular standards with drums | 100 and 98 | 100 and 98 |

The gain is where the player keeps a pulse and bends it: Schubert's *Moment musical* no. 3 goes from 41 to 76, a Mozart sonata movement from 68 to 91, and the *Turkish March* from 77 to 97.

## Limits

- About half of the bar lines in freely played piano music are still wrong. Where the tracker loses the pulse itself, as in Chopin or Brahms, no choice of bar starts helps.
- A song that begins off the beat may be followed half a beat late, and then every bar is.
- 6/8 with a strong second half looks like bars of 3/4 half as long; the review notes say so when the beat is fast.
- Bars of five are not looked for. When you choose 5/4, they are followed the same way.
