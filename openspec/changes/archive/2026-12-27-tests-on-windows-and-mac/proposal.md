# Tests on Windows and Mac

## Why

The README offers PopEx for Windows and Macs, but the test suite ran on Linux only. For Macs even the first start was untested. The first runs: a score is made from a synthetic recording on both, and all tests about PopEx's own behaviour pass. The failures were in the tests: scripts too long for a Windows command line, output read in another character set, a comparison to the last digit, and a deletion that Windows cannot do.

## What changes

- A workflow runs the whole suite and the synthetic recording on Windows and on a Mac with an Apple chip, each with Python 3.10 and 3.14: after every merge, and on pull requests that touch dependencies, runtimes or start scripts.
- Tests hand their scripts to Node through its input, in UTF-8.
- The README says what is tested where.
