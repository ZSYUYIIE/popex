## Context

Detector choices measured on held-out songs before writing this change: per-band thresholds, logistic regression, small neural networks and boosted trees. Trees were the most reliable on recordings unlike the training clips: three false snares on real solo piano against 20 to 30 for the networks.

## Decisions

- **Own model instead of a third-party one.** Published drum transcription weights either have non-commercial terms or need a large runtime. Trees over a few measured quantities run in plain NumPy and are explainable.
- **Training clips are composed, not recorded.** This avoids any dataset licence. The clips vary parts, kits, tempo, balance, dullness and loudness, and a third of the kits are synthesised, so the trees do not learn one sample library.
- **Held-out checks.** The seven reference songs, their variants with other kits, and real recordings without drums were never used for training.
- **A drum part must keep coming back.** Single plucks and consonants pass any per-onset test sooner or later. Requiring two voices to repeat nearby removes them without touching real drum parts.
- **Raw events keep their format.** Later stages and corrections work unchanged. Events are renumbered by a new transcription, which corrections follow since Cycle 80.

## Risks

- Sampled instruments are easier than real recordings. The documentation says so.
- Covered hi-hats are suggested by their neighbours, so hi-hats that rest on the kick and snare gain some extra hits. These carry a warning on the raw event.
