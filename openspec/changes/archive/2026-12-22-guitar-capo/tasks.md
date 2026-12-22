## 1. Capo

- [x] 1.1 `tuned_instrument(..., capo)` with raised strings, frets counted from the capo and the capo on the instrument
- [x] 1.2 Optional guitar-only `capo` in the tablature request; export carries it; MusicXML marks "Capo n"
- [x] 1.3 API reports the capo; the panel offers a Guitar capo select

## 2. Verification

- [x] 2.1 Tests (`tests/test_tab_capo.py`), including MusicXML 3.1 schema validation
- [x] 2.2 Browser: choose a guitar line and capo 3, rebuild, see frets counted from the capo and "Capo 3" in the notation view
- [x] 2.3 README status, API and Known limitations updated
