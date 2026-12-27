# Which Python

## Why

The README asks for "Python 3.10 or newer". The newest Python is 3.15, and onnxruntime, which hears the notes, has no package for it (1.32.0 stops at 3.14). Someone with a current Python fails at the first step, with a message about onnxruntime, after the Windows check called that Python fine. The published packages were looked up for the other computers as well:

- Mac with an Intel processor: no onnxruntime from 1.24 on, so Python 3.13 is the last.
- Mac with an Apple chip: Python 3.14 needs macOS 14.
- Python for ARM on Windows: soxr, which librosa needs, has no package.

## What changes

- The package says 3.10 to 3.14, so pip stops at once and names the reason.
- The Windows check says the same, and names the Python for ARM.
- The README has a table: which Python for which computer, and what of it was tested.

No behaviour of the app changes.
