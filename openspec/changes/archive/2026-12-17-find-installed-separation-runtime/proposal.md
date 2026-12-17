# Proposal

## Why

Separated stems are what make the parts, the sevenths and the bass tablature reliable, but on main (709c79d) a musician who has never set them up never learns this.

- The recording page shows no separation panel at all; the job's `separation` is `null` while separation is off.
- Even after running the PopEx installer, separation stays off until four environment variables are set by hand: the enable flag, the worker path, the runtime lock and the profile. The installer already puts the runtime in a fixed default folder.

So the complete workflow's "separate useful stems" step is effectively hidden from normal use.

## What Changes

- When `STEM_SEPARATION_ENABLED` is not set, PopEx looks for a runtime installed by its own installer in the default folder for this computer, and turns separation on with that runtime if it is there:
  - Windows: `%LOCALAPPDATA%\PopEx\runtimes\windows-x86_64-cpu-cpython313`;
  - Linux: `${XDG_DATA_HOME:-~/.local/share}/popex/runtimes/linux-x86_64-cpu-cpython313`, or the installer's `POPEX_DEMUCS_LINUX_CPU_DIR`.

  An explicit `STEM_SEPARATION_ENABLED` and explicit worker, lock or profile settings still win. The model download still needs the musician's consent.
- `/api/health` reports `stemSeparation` (on or off, found automatically or not, and this computer's one-time setup command, which is the repository's installer script and contains no local path). It never affects the health status.
- When separation is not set up, each recording's review section shows a short **Separated stems** panel. It says what the full-mix draft lacks and gives the setup command, or says that no ready-made setup exists for this computer.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `stem-separation`: separation is off unless its runtime is installed or it is explicitly enabled, and the page explains how to set it up.

## Impact

- `app/config.py` (detection), `app/main.py` (health), `app/static/app.js` and `styles.css` (panel), README configuration and setup notes.
- No change to the separation worker, consent, manifests or saved data.
