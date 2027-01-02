# Third-party notices

PopEx itself is licensed under the MIT License. Third-party software, model weights, datasets, media, fonts, and other assets retain their own licenses and copyright notices.

This file is an inventory and maintenance guide. It does not replace upstream license texts. Distributors of PopEx binaries, containers, installers, model bundles, or datasets must review the exact versions they distribute and include all notices required by those versions.

## Current direct Python dependencies

The current dependency declarations are maintained in `pyproject.toml`.

| Component | Current declared use | Upstream license | Upstream project |
| --- | --- | --- | --- |
| FastAPI | Web application and API framework | MIT | https://github.com/fastapi/fastapi |
| python-multipart | Multipart file uploads | Apache-2.0 | https://github.com/Kludex/python-multipart |
| yt-dlp | User-directed supported URL extraction | Unlicense | https://github.com/yt-dlp/yt-dlp |
| Deno | Optional (`popex[links]` and the Docker image): runs a site's own scripts for yt-dlp where Node.js is missing | MIT; the program contains V8 (BSD-3-Clause) and other parts under their own licenses | https://github.com/denoland/deno |
| librosa | Audio feature, tempo, beat, chroma, and tuning analysis | ISC | https://github.com/librosa/librosa |
| NumPy | Numerical arrays and signal-processing support | BSD-3-Clause, with separately licensed bundled components | https://github.com/numpy/numpy |
| SciPy | Scientific and signal-processing support | BSD-3-Clause, with separately licensed bundled components | https://github.com/scipy/scipy |
| SoundFile | Audio file reading through libsndfile | BSD-3-Clause | https://github.com/bastibe/python-soundfile |
| ONNX Runtime | CPU inference for the bundled Basic Pitch note model | MIT | https://github.com/microsoft/onnxruntime |
| pytest | Development tests | MIT | https://github.com/pytest-dev/pytest |
| pytest-xdist, execnet | Development tests in several processes | MIT | https://github.com/pytest-dev/pytest-xdist, https://github.com/pytest-dev/execnet |
| HTTPX | Development and API tests | BSD-3-Clause | https://github.com/encode/httpx |
| setuptools | Python build backend | MIT | https://github.com/pypa/setuptools |

The `fastapi[standard]` extra and other packages introduce transitive dependencies. Their licenses must also be captured when producing a distributable lockfile, container, installer, or binary release.

## Bundled web fonts

The web interface self-hosts these fonts from `app/static/fonts/`. They are unmodified files from the listed packages and are licensed under the SIL Open Font License 1.1, not under PopEx's MIT License. The full license texts ship next to the fonts.

| Font | Files | Source package and version | License | Notice file |
| --- | --- | --- | --- | --- |
| Geist (sans, variable) | `Geist-Variable.woff2` | npm `geist` 1.7.2 (`dist/fonts/geist-sans`); Copyright (c) 2023 Vercel, in collaboration with basement.studio | SIL OFL 1.1 | `app/static/fonts/LICENSE-Geist-OFL.txt` |

The OFL allows bundling and redistribution with software as long as the fonts are not sold by themselves and the license accompanies them. The license declares no Reserved Font Name. If the fonts are modified (for example re-subset), the OFL renaming and notice rules apply.

## Bundled browser notation renderer

The local notation page self-hosts **OpenSheetMusicDisplay 2.2.1**, BSD-3-Clause
(Copyright 2019 PhonicScore), not PopEx MIT code. The exact, unmodified npm
browser file and hash inventory are in `app/static/vendor/osmd-2.2.1/manifest.json`.
It is loaded only when opening the notation page, with no runtime CDN, account,
telemetry, paid service, model weights or training dataset.

Bundled runtime sources are VexFlow 1.2.93 with the OSMD 2.2.1 patch (MIT/BSD),
loglevel 1.9.2 and typescript-collections 1.3.3 (MIT), and JSZip 3.10.1 (MIT option
chosen) containing lie 3.3.0, immediate 3.0.6, pako 1.0.5 (MIT plus zlib notices)
and setimmediate 1.0.5 (MIT). Embedded VexFlow-18/Gonville outlines are not separate
web-font files; Gonville's author allows unrestricted use of the font outlines,
with VexFlow/OSMD additions retaining their own notices. No demo/test fonts or
recordings are included. See the exact audit in
[local score notation](docs/local-score-notation.md).

The complete upstream notices ship beside the script as
`opensheetmusicdisplay.min.js.LICENSE.txt` and are linked by the notation page.
Redistribution/commercial use is allowed under the respective permissive terms;
preserve the notices and do not imply endorsement. This is a version-specific
integration conditionally approved by the user on 2026-10-16; the completed
dependency/font audit is recorded in the linked document.

## Bundled note model

PopEx bundles the **Basic Pitch** note-detection model and a reduced port of its inference code.

| Item | Detail |
| --- | --- |
| Component | Spotify Basic Pitch 0.4.0, ICASSP 2022 model, ONNX serialization (`nmp.onnx`) |
| Location | `app/models/basic_pitch/nmp.onnx` (230,444 bytes) |
| SHA-256 | `2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec`, checked before the model is loaded |
| Source | https://github.com/spotify/basic-pitch (PyPI `basic-pitch` 0.4.0, `basic_pitch/saved_models/icassp_2022/nmp.onnx`) |
| Code and weights licence | Apache License 2.0, Copyright 2022 Spotify AB |
| Notice files | `app/models/basic_pitch/LICENSE` and `app/models/basic_pitch/NOTICE`, unmodified from the 0.4.0 distribution |
| Ported code | `app/note_model.py` adapts `basic_pitch/inference.py` and `basic_pitch/note_creation.py` (windowing, output unwrapping, onset inference, polyphonic note decoding); pitch bends and MIDI writing are omitted. The file states that it is a modified port. |
| Runtime | ONNX Runtime (MIT), CPU only; no download at run time |
| Redistribution | Allowed under Apache-2.0 with the licence and NOTICE kept alongside |
| Commercial use | Allowed by the Apache-2.0 licence of the code and weights |

Training data, as recorded in the upstream training configuration: GuitarSet, iKala, MAESTRO, MedleyDB-Pitch and Slakh. These datasets carry their own terms (some are non-commercial or restricted). Spotify publishes the trained weights under Apache-2.0; PopEx relies on that grant and does not redistribute any training data. Distributors with strict provenance requirements should review this themselves.

## Bar line weights fitted on POP909

Two numbers in `app/beat_grid.py` (`_HALF_BAR_HARMONY_WEIGHTS`), which weigh how far the harmony moves on beat 1 against beat 3, were fitted on statistics of the POP909 dataset. No file, note or label of the dataset is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Dataset | POP909, https://github.com/music-x-lab/POP909-Dataset |
| Licence | MIT License, Copyright (c) 2020 Music X Lab |
| Citation | Z. Wang, K. Chen, J. Jiang, Y. Zhang, M. Xu, S. Dai, G. Bin, G. Xia: "POP909: A Pop-song Dataset for Music Arrangement Generation", ISMIR 2020 |
| Use | Fitting two weights, and local measurements on songs left out of that fit |

## Melody model (made for PopEx)

`app/models/melody-line-v8.json` is part of PopEx and covered by its MIT License. `scripts/train_melody_line.py` makes it from songs of the two datasets below, played as audio. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Songs while training | 1,992 passages from songs of the OpenScore Lieder Corpus (CC0 1.0) and of POP909 (MIT License, Copyright (c) 2020 Music X Lab), cited above and below |
| Sounds while training | FluidR3 GM 3.1 (MIT License, Copyright (c) 2000-2002, 2008 Frank Wen) and MuseScore General (MIT License, S. Christian Collins, derived from FluidR3) |
| Voice while training | Two tunes in five are sung by `scripts/made_up_singer.py`, part of PopEx; no voice was recorded, sampled or imitated |
| Tools while training | FluidSynth (LGPL-2.1-or-later), run as a separate program; scikit-learn (BSD-3-Clause); lxml (BSD-3-Clause) |

## Model of repeated tunes (made for PopEx)

`app/models/tune-repeats-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_tune_repeats.py` makes it from whole songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) with made-up bass lines and drums, and of the OpenScore Lieder Corpus (CC0), played with the sounds, tools and made-up singer of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Played notes model (made for PopEx)

`app/models/played-notes-v8.json` is part of PopEx and covered by its MIT License. `scripts/train_played_notes.py` makes it from the same songs, sounds and tools as the melody model above, 1,462 passages of the OpenScore Lieder Corpus and POP909 for a full mix, the latter also with their chord labels struck in made-up rhythms, with all parts about equally loud, and finished as in a studio by code written for PopEx (`scripts/studio.py`); the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Further tune model (made for PopEx)

`app/models/tune-again-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_tune_again.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab), some sung by the made-up singer, and from pieces that `scripts/measure_styles.py` and `scripts/more_styles.py` compose by rules, played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Accompaniment model (made for PopEx)

`app/models/played-again-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_played_again.py` makes it from the same songs, pieces, sounds and tools as the further tune model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Missing notes model (made for PopEx)

`app/models/missing-notes-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_missing_notes.py` makes it from 400 of the same songs and pieces, with the same sounds and tools, as the further tune model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Bass line model (made for PopEx)

`app/models/bass-line-v3.json` is part of PopEx and covered by its MIT License. `scripts/train_bass_line.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) with the made-up bass lines of the bass strikes model below, and from songs of the OpenScore Lieder Corpus (CC0), played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Third bass look model (made for PopEx)

`app/models/bass-again-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_bass_again.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) with made-up bass lines, and from pieces that `scripts/measure_styles.py` and `scripts/more_styles.py` compose by rules, played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Bass strikes model (made for PopEx)

`app/models/bass-strikes-v3.json` is part of PopEx and covered by its MIT License. `scripts/train_bass_strikes.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) with made-up bass lines, and from songs of the OpenScore Lieder Corpus (CC0), played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Deep bass model (made for PopEx)

`app/models/deep-bass-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_deep_bass.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) with made-up bass lines, played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Tune strikes model (made for PopEx)

`app/models/tune-strikes-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_tune_strikes.py` makes it from songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab) and of the OpenScore Lieder Corpus (CC0), played with the sounds and tools of the melody model above; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Metre weights fitted on the OpenScore Lieder Corpus

The weights in `app/metre_from_notes.py` (`_WEIGHTS`, `_BIAS`), which say whether six pulses group in pairs or in threes, and one number in `app/tonal_context.py` (`_SIGNATURE_ODDS`), which says how much the share of notes on a key signature tells, were fitted on statistics of public-domain songs. So were the four numbers in `app/spelling.py` (`_ROOT_REACH`, `_NOTE_REACH`) that say how far names reach to the flat side of a key. No score of the corpus is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Dataset | OpenScore Lieder Corpus, https://github.com/OpenScore/Lieder |
| Licence | Creative Commons Zero (CC0 1.0) |
| Citation | M. R. H. Gotham, P. Jonas: "The OpenScore Lieder Corpus", Music Encoding Conference 2021 |
| Use | Fitting 28 numbers, and local measurements on ten songs left out of that fit |

## Drummers of the Groove MIDI Dataset (measuring only)

`scripts/measure_pop_songs.py --drummers` can have real drummers play to the songs it measures. The dataset is not included in PopEx, not needed to run it, and no model or number of PopEx was trained or fitted on it.

| Item | Detail |
| --- | --- |
| Dataset | Groove MIDI Dataset v1.0.0, MIDI only, https://magenta.tensorflow.org/datasets/groove |
| Licence | Creative Commons Attribution 4.0 International (CC BY 4.0), Google LLC |
| Citation | J. Gillick, A. Roberts, J. Engel, D. Eck, D. Bamman: "Learning to Groove with Inverse Sequence Transformations", ICML 2019 |
| Changes | Takes are moved to the beats of another song, repeated or cut, and some pads get another General MIDI number |

## Groove model (made for PopEx)

`app/models/groove-bars-v2.json` is part of PopEx and covered by its MIT License. `scripts/train_groove_bars.py` makes it from the written notes, chords and bar lines of 718 songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above), with a bass and drums that the script makes up. It holds only thresholds of decision trees: no song, note or label of the dataset is included.

| Item | Detail |
| --- | --- |
| Songs while training | 7,649 passages; the songs PopEx is tested or measured on are left out |
| Tools while training | scikit-learn (BSD-3-Clause) |

## 6/8 weights fitted on the OpenScore Lieder Corpus

Thirteen numbers in `app/six_eight.py`, which weigh how often each eighth of a bar is played, were fitted by `scripts/fit_six_eight.py` on 507 songs of the [OpenScore Lieder Corpus](https://github.com/OpenScore/Lieder) (CC0 1.0). No file or note of the corpus is included in PopEx or needed to run it.

Eight numbers in `app/two_hands.py`, which weigh how an accompaniment is divided between two hands, were set in trials on up to 500 piano parts of the same corpus and checked on others by `scripts/check_two_hands.py`. Again no file or note is included or needed.

## Bars with drums model (made for PopEx)

`app/models/drummed-bars-v2.json` is part of PopEx and covered by its MIT License. `scripts/train_drummed_bars.py` makes it from the notes, chords, beats and bar lines of 718 songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above) with a made-up bass and made-up drummers; the songs PopEx is tested on are left out. It holds decision thresholds only: no song, note or label is included or needed to run it.

## Chord chances model (made for PopEx)

`app/models/chord-chances-v2.json` is part of PopEx and covered by its MIT License. `scripts/train_chord_chances.py` makes it from songs, chord labels and beats of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above), played with the sounds and tools of the melody model, a third of them finished as in a studio; the songs PopEx is tested on are left out. It holds the weights of a small network and how often one kind of chord follows another in all songs together; no song, note, label or sound of them is included in PopEx or needed to run it.

## Chord sevenths model (made for PopEx)

`app/models/chord-sevenths-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_chord_sevenths.py` makes it from songs, chord labels and beats of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above), played with the sounds and tools of the melody model; the songs PopEx is tested on are left out. It holds decision thresholds only; no song, note, label or sound of them is included in PopEx or needed to run it.

## Tune beat table (made for PopEx)

`app/models/tune-beats-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_tune_beats.py` makes it from the melodies and beats of 855 songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above); the songs PopEx is tested on are left out. It holds how common each place of a note in the beat is with each length, 960 numbers for all songs together: no song, note or label of the dataset is included or needed to run it.

## Bar start model (made for PopEx)

`app/models/bar-starts-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_bar_starts.py` makes it from the written notes and bar lines of the OpenScore Lieder Corpus (CC0 1.0, cited above). It holds decision thresholds only; no song or note of the corpus is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Songs while training | 2,020 passages; the ten songs PopEx is tested on are left out |
| Tools while training | scikit-learn (BSD-3-Clause), lxml (BSD-3-Clause) |

## Pulse model (made for PopEx)

`app/models/pulse-level-v2.json` is part of PopEx and covered by its MIT License. `scripts/train_pulse_level.py` makes it from the written notes, chords and bar lines of 718 songs of POP909 (MIT License, Copyright (c) 2020 Music X Lab, cited above), with a bass and chords that the scripts make up, and from the notes and bar lines of the OpenScore Lieder Corpus (CC0 1.0, cited above). A minute of some of the pop songs is also played with the soundfont FluidR3 GM (MIT License, cited above) and a made-up singer, and drafted by PopEx. The model holds decision thresholds only; no song, sound, note or label is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Songs while training | 5,722 passages; the songs PopEx is tested on are left out |
| Tools while training | scikit-learn (BSD-3-Clause), lxml (BSD-3-Clause) |

## Model for music in threes (made for PopEx)

`app/models/three-or-six-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_three_or_six.py` makes it from the notes, bar lines and tempos of the OpenScore Lieder Corpus (CC0 1.0, cited above). Forty seconds of these songs are also played with the soundfonts FluidR3 GM and MuseScore General (both MIT License) and a made-up singer, and drafted by PopEx. The model holds decision thresholds only; no song, sound, note or label is included in PopEx or needed to run it.

| Item | Detail |
| --- | --- |
| Songs while training | 2,896 passages; the ten songs PopEx is tested on are left out |
| Tools while training | scikit-learn (BSD-3-Clause), lxml (BSD-3-Clause), fluidsynth (LGPL-2.1-or-later) |

## Drum voice model (made for PopEx)

`app/models/drum-voices-v8.json` and `app/models/drum-voices-worn-v4.json` are part of PopEx and covered by its MIT License. `scripts/train_drum_voices.py` makes them from clips it composes itself and plays with the sound fonts and sampled drum kits below. No recording of music, dataset or pretrained model is involved.

| Item | Detail |
| --- | --- |
| Sound source while training | FluidR3 GM 3.1 sound font, Copyright (c) 2000-2002, 2008 Frank Wen, MIT License; MuseScore General sound font 0.2 (lite), S. Christian Collins, derived from FluidR3, MIT License; a drum synthesiser inside the script; and seven recorded drum kits, see below |
| Tools while training | FluidSynth (LGPL-2.1-or-later), run as a separate program; scikit-learn (BSD-3-Clause) |
| Redistribution | Neither the sound fonts, the kits, the tools nor the clips are included in PopEx. Only the trees' thresholds are. |

The recorded kits are read by `scripts/recorded_kits.py`, while training and measuring only. Their single strokes are chosen, mixed, tuned, damped and coloured by the script:

| Kit | Source and version | License |
| --- | --- | --- |
| Virtuosity Drums | https://github.com/sfzinstruments/virtuosity_drums, commit `9f04cf9a` | CC0 1.0 |
| Big Rusty Drums, by Karoryfer Samples | https://github.com/sfzinstruments/karoryfer.big-rusty-drums, commit `f07ce00d` | CC0 1.0 |
| Unruly Drums, by Karoryfer Samples | https://github.com/sfzinstruments/karoryfer.unruly-drums, commit `9bf75c2a` | CC0 1.0 |
| Swirly Drums, by Karoryfer Samples | https://github.com/sfzinstruments/karoryfer.swirly-drums, commit `c40dafe0` | CC0 1.0 |
| Gogodze Phu Vol II, by Karoryfer Samples | https://github.com/sfzinstruments/karoryfer.gogodze-phu-vol-ii, commit `69a0274c` | CC0 1.0 |
| MuldjordKit, by Lars Muldjord for DrumGizmo, SFZ version by kinwie | https://github.com/sfzinstruments/drumgizmo.muldjordkit, commit `fc165714` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| DRSKit, by Lars Muldjord, Bent Bisballe Nyeng and the DrumGizmo team with Jes Eiler of DRSDrums, SFZ version by kinwie | https://github.com/sfzinstruments/drumgizmo.drskit, commit `b0144899` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

`tests/fixtures/recorded-kit-beat.ogg` is five seconds of a beat composed for PopEx and played with single strokes of Virtuosity Drums (CC0 1.0).

## Open hi-hat model (made for PopEx)

`app/models/open-hihat-v1.json` is part of PopEx and covered by its MIT License. `scripts/train_open_hihat.py` makes it from clips it composes itself and plays with the two sound fonts and the seven recorded kits of the drum voice model above. No recording of music, dataset or pretrained model is involved.

| Item | Detail |
| --- | --- |
| Tools while training | FluidSynth (LGPL-2.1-or-later), run as a separate program; scikit-learn (BSD-3-Clause) |
| Redistribution | Neither the sound fonts, the kits, the tools nor the clips are included in PopEx. Only the trees' thresholds are. |

Two more recorded kits were used for measuring only. No model or number of PopEx was trained or fitted on them, and they are not included in PopEx:

| Kit | Source and version | License |
| --- | --- | --- |
| Naked Drums, by Wilkinson Audio, SFZ version by kinwie | https://github.com/sfzinstruments/WilkinsonAudio.NakedDrums, commit `407732a5` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| SM Drums, "Deeply Sampled Free Drums" | https://github.com/sfzinstruments/SMDrums, commit `32cfbff5` | Listed as public domain by the SFZ instrument catalogue. The repository holds no license file, so it is not used for teaching and nothing of it is redistributed. |

`tests/fixtures/open-hihat-beat.ogg` is thirteen seconds of a beat composed for PopEx and played with single strokes of Virtuosity Drums (CC0 1.0) and of the hi-hat of the Versilian Community Sample Library (https://github.com/sgossner/VCSL, CC0 1.0).

## Development workflow skills (OpenSpec)

The OpenSpec agent skills in `.agents/skills/openspec*/`, linked from `.claude/skills/`, and the `openspec/config.yaml` layout come from OpenSpec 2.4.1 (`@fission-ai/openspec`, https://github.com/Fission-AI/OpenSpec), Copyright (c) 2025 Fission AI Inc. They are licensed under the MIT License; the licence text is kept at `.agents/skills/LICENSE-openspec`.

| Item | Detail |
| --- | --- |
| Use | Contributor workflow only: agents plan, apply and archive changes as specs. The application never loads them. |
| CLI | Not a PopEx dependency. Contributors run `npx @fission-ai/openspec@2.4.1` or a separate install, with `OPENSPEC_TELEMETRY=0` so that no usage statistics leave the machine. |
| Redistribution | Allowed under MIT with the copyright and licence kept |

## External runtime tools

| Component | Use | Licensing note |
| --- | --- | --- |
| FFmpeg / ffprobe | Media probing, extraction, and WAV normalization | FFmpeg may be distributed under LGPL or GPL terms depending on how a particular build is configured. PopEx does not treat every FFmpeg binary as having the same license. Distributors must inspect their chosen build. |
| Node.js | Runtime used by the current URL extraction setup | Node.js is distributed under the MIT License and includes third-party components with their own notices. |
| libsndfile | Native audio I/O used through SoundFile | Distributed under LGPL-2.1-or-later. Packaging must preserve the applicable terms and notices. |

System-installed tools are not relicensed by PopEx.

## Audited optional Demucs separation capability

The licensing and packaging decision is recorded in [docs/decisions/demucs-integration.md](docs/decisions/demucs-integration.md). This audit does not add Demucs or PyTorch to PopEx's default dependencies and does not bundle model weights.

### Software source and packages

| Component evaluated | Intended use | License and required notice | PopEx status |
| --- | --- | --- | --- |
| Demucs `4.1.0` from `adefossez/demucs` | Optional local four-stem separation | MIT; distributions containing Demucs must preserve the Meta Platforms copyright and MIT permission notice from the exact release | Approved only for an optional, platform-specific separation runtime; not currently declared in `pyproject.toml` and not bundled |
| PyTorch, with `2.13.0` reviewed as the current compatibility reference | Tensor runtime used by Demucs | BSD-style top-level source license plus separately licensed bundled components; distributors must include the exact license and notice inventory shipped with the selected wheel or native package | Optional runtime only; no universal version or accelerator build is approved by this audit |
| TorchAudio | Demucs training support, not pretrained separation runtime | BSD-2-Clause; binary releases must match the exact PyTorch version | Not required, not approved for the PopEx separation runtime, and not bundled |
| `huggingface_hub`, safetensors, `sphn`, `julius`, `einops`, `lameenc`, PyYAML, tqdm, and other Demucs runtime dependencies | Model acquisition, safe tensor loading, audio decoding, signal processing, and progress reporting | Each retains its own license and notices | Transitive optional dependencies only; capture exact versions and notices in each platform runtime profile |

Demucs source may be redistributed under MIT terms. PyTorch packages are large native distributions and differ by platform and compute backend. A release containing either component must inventory the exact files it ships; this table is not a substitute for that release inventory.

### `htdemucs` model weights

| Asset evaluated | Official source | Declared license | Size and identity | PopEx status |
| --- | --- | --- | --- | --- |
| `htdemucs` / `955717e8.safetensors` | `adefossez/HTDemucs` on Hugging Face, revision `bf35a81b663819a8255c8fefee17f9d812b786b5` | MIT in the official model repository metadata and model card | Approximately 84 MB; SHA-256 `d9fa14133cfcc034a6758923bb3a8ca9f8dfd0b582134643bbf83f72c17576dd` | Runtime download after explicit user action is approved; not bundled, not downloaded at startup, and not committed |

For the exact artifacts evaluated, Demucs source and the official `htdemucs` weights are both declared MIT-licensed. They remain separate third-party artifacts. Do not state that the weights are licensed by PopEx or infer their license from the Demucs source alone.

The official model repository currently provides MIT license metadata and a model card rather than a standalone full license file. If a future PopEx release redistributes the weights, that release must capture the exact model revision, model card, checkpoint hash, applicable MIT notice, and attribution. This audit deliberately approves runtime download instead of redistribution.

### Runtime-downloaded assets and cache

Demucs 4.1.0 normally obtains the `htdemucs` YAML and safetensors checkpoint through Hugging Face and stores them in the standard Hugging Face cache. PopEx must:

- request the reviewed official model explicitly, preferably as `hf://adefossez/htdemucs`;
- avoid Demucs's generic-name fallback to legacy AWS `.th` checkpoints;
- initiate the download only after a clear user separation action;
- disclose the model source, license, approximate size, and cache location;
- keep model caches out of Git, base packages, containers, installers, and release archives;
- disable telemetry and implicit credential sending in the PopEx-managed model runtime;
- record the resolved model revision and checkpoint hash with generated results;
- support offline reuse only after the complete model is cached and verified.

Downloading a public model file does not grant PopEx any rights to a user's source audio. Private audio must remain local and must not be sent to the model host.

### Training datasets and provenance

Official Demucs documentation states that `htdemucs` was trained on MUSDB/MUSDB-HQ plus an additional collection of 800 songs.

MUSDB18 and MUSDB18-HQ are not MIT-licensed audio datasets. Their official records restrict the recordings to educational use and prohibit commercial use without permission from the relevant copyright holders. The collection contains material with multiple source-specific terms, including Creative Commons non-commercial share-alike material. The `musdb` Python parser is MIT-licensed, but that license does not apply to the recordings.

The official Demucs sources inspected do not provide a track-level identity or license inventory for the additional 800-song training collection. Exported model metadata contains internal dataset paths, not redistribution permission.

PopEx does not bundle, download, test with, or redistribute these training datasets. The released model repository's MIT declaration is recorded separately from the training-data restrictions. The missing 800-song provenance remains an explicit risk for any future model redistribution or public/commercial packaging decision.

### Commercial use and redistribution summary

- Demucs 4.1.0 source: commercial use and redistribution permitted by MIT, with notice preservation.
- Official `htdemucs` checkpoint: commercial use and redistribution are stated as permitted by the model repository's MIT declaration, but PopEx does not bundle it under this decision.
- PyTorch and transitive packages: redistribution permitted only under each exact component's terms and notices.
- MUSDB/MUSDB-HQ recordings: commercial use is restricted by the dataset agreement; do not redistribute.
- Additional 800-song collection: license inventory unresolved; do not redistribute or characterize as approved.

## Models, datasets, and future components

A component is not approved for bundling merely because it is mentioned in the roadmap.

Before adding a model, dataset, renderer, transcription library, font, or bundled asset, the implementing agent must record:

- exact component and version;
- source-code license;
- model-weight license, if separate;
- dataset or training-data restrictions, where known and relevant;
- whether commercial use is allowed;
- whether redistribution is allowed;
- required attribution or notice text;
- whether the component can be downloaded by the user instead of redistributed;
- compatibility with PopEx's MIT-licensed, free, local-first core.

Current roadmap candidates that still require version-specific review when integrated include:

| Candidate | Planned purpose | Current repository status |
| --- | --- | --- |
| `adefossez/demucs` `4.1.0` with official `htdemucs` weights | Local source separation | Optional architecture approved with conditions; package, PyTorch runtime, and weights are not bundled; no universal `pyproject.toml` extra is currently safe |
| Spotify Basic Pitch 0.4.0 (ICASSP 2022 model) | Note detection on separated stems | Approved and bundled; see Bundled note model above |
| music21 | Symbolic music and MusicXML construction | Candidate only; not yet approved or bundled |
| pretty_midi | MIDI generation and manipulation | Candidate only; not yet approved or bundled |
| OpenSheetMusicDisplay 2.2.1 | Local browser score rendering | Approved and audited version above; Verovio is not bundled |
| Drum/percussion transcription model | Percussion-event extraction | Made for PopEx, see Drum voice model above; no third-party model |

## Music and generated content

The PopEx MIT License does not grant rights to:

- uploaded or linked recordings;
- musical compositions;
- lyrics;
- arrangements;
- performances;
- artwork or metadata supplied by third parties;
- generated transcriptions of third-party works.

Users remain responsible for obtaining any rights required for their inputs and uses. This statement does not remove responsibilities that may apply to a future public platform operator. Public publishing, attribution, moderation, takedown, and rights workflows are deferred and are not part of the personal-use MVP.

## Release checklist

Before publishing a release artifact:

1. Generate an exact dependency inventory from the release environment.
2. Review direct and transitive licenses.
3. Review bundled native libraries separately from Python or JavaScript wrappers.
4. Review source-code, model-weight, and dataset licenses independently.
5. Include required license texts and copyright notices.
6. Confirm that no private audio, generated score, model cache, or development dataset is included accidentally.
7. For an optional separation profile, record the exact Demucs, PyTorch, accelerator, model-repository revision, checkpoint hash, and transitive package versions.
8. Confirm that no model is downloaded during application startup and no implicit credentials or telemetry are sent.
9. Update this file when the bundled dependency set changes.

When this file conflicts with an upstream license, the upstream license controls.
