# Checked on the oldest and the newest Python

## Why

The README promises Python 3.10 or newer, and every check ran on 3.13 only. Run by hand, the tests pass on 3.14; on 3.10 one fails, because the test itself reads a file with a module that came with 3.11. The app works on both.

Installing also warns that the way PopEx names its license stops being supported by setuptools on 18 February 2027. The build takes the newest setuptools there is, so from then on a new installation could fail, with nothing changed in PopEx.

## What changes

- The license is named as `MIT` (SPDX), in the app and in the Demucs worker. This needs setuptools 77; the worker's locked runtime has 78.1.0.
- Every change is tested on Python 3.10 and 3.14 as well.
- The one test works on 3.10.

No behaviour of the app changes.
