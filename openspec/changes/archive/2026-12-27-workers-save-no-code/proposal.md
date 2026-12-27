# Processes of the training scripts save no compiled code

## Why

The training scripts use several processes. On a computer where librosa has never compiled its inner loops, these are killed with a segmentation fault, and what they leave next to librosa can kill every later process (#656).

numba saves a compiled function and a wrapper that calls it under a name that only fits this function. When processes compile the same function at once, one loads the wrapper of another next to its own function, and the name leads to address 0. A lock around single reads and writes does not help, which was tried: the function and its wrapper are saved one after the other.

## What changes

- One helper, `scripts/workers.py`, makes the pools of all 16 scripts. Their processes use compiled code that is there and save none.
- No behaviour of the app changes. The server has had a folder of its own since `app/compiled_cache.py`.
