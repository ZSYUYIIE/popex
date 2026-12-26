# stem-separation Specification

## Purpose

Splits a recording into vocals, bass, drums and accompaniment on the musician's machine, only when they have set it up and agreed, so that later steps hear each instrument more clearly.

## Requirements

### Requirement: Optional and consented separation
Stem separation SHALL be optional: off unless its runtime is installed in the PopEx installer's default folder or separation is explicitly enabled, and an explicit setting always wins. The base application SHALL stay fully usable without the separation runtime, model weights, a GPU or network access.

#### Scenario: No separation runtime
- **WHEN** a recording is drafted on a machine without the separation runtime
- **THEN** drafting skips separation with a stated reason and continues from the full mix

#### Scenario: First use needs consent
- **WHEN** separation would need to prepare or download model weights for the first time
- **THEN** nothing is downloaded unless the musician explicitly allows it

#### Scenario: Runtime installed in the default folder
- **WHEN** the PopEx installer has put the separation runtime in its default folder and `STEM_SEPARATION_ENABLED` is not set
- **THEN** PopEx starts with separation available, using that runtime

#### Scenario: Explicitly off
- **WHEN** `STEM_SEPARATION_ENABLED` is false
- **THEN** separation stays off even when a runtime is installed

### Requirement: Verified stem publication
Separated stems SHALL be published as one manifest of four stems (vocals, bass, drums, other), with revision and SHA-256 records, and be served for preview and download only through that manifest.

#### Scenario: Stems ready
- **WHEN** separation completes
- **THEN** the four stems can be previewed and downloaded, and later steps use them as evidence

### Requirement: Setup guidance when separation is off
When separation is not set up, the draft of each recording SHALL offer, closed and near the message about it, what separation improves and the steps to set it up on this computer, without exposing local paths. It SHALL be left out while a draft runs and where stems exist.

#### Scenario: Supported computer
- **WHEN** a Linux or Windows x86-64 computer has no separation runtime
- **THEN** the draft shows the one-time installer command with a button that copies it, says that PopEx finds the runtime after a restart, and names the choice that separates the instruments

#### Scenario: The browser refuses to copy
- **WHEN** the command cannot be put on the clipboard
- **THEN** it is selected, and the page says to copy it with the keyboard

#### Scenario: Unsupported computer
- **WHEN** no installer profile fits the computer
- **THEN** the help says that no ready-made separation setup exists for it yet
