# stem-separation Specification

## Purpose

Splits a recording into vocals, bass, drums and accompaniment on the musician's machine, only when they have set it up and agreed, so that later steps hear each instrument more clearly.

## Requirements

### Requirement: Optional and consented separation
Stem separation SHALL be optional and off by default. The base application SHALL stay fully usable without the separation runtime, model weights, a GPU or network access.

#### Scenario: No separation runtime
- **WHEN** a recording is drafted on a machine without the separation runtime
- **THEN** drafting skips separation with a stated reason and continues from the full mix

#### Scenario: First use needs consent
- **WHEN** separation would need to prepare or download model weights for the first time
- **THEN** nothing is downloaded unless the musician explicitly allows it

### Requirement: Verified stem publication
Separated stems SHALL be published as one manifest of four stems (vocals, bass, drums, other), with revision and SHA-256 records, and be served for preview and download only through that manifest.

#### Scenario: Stems ready
- **WHEN** separation completes
- **THEN** the four stems can be previewed and downloaded, and later steps use them as evidence
