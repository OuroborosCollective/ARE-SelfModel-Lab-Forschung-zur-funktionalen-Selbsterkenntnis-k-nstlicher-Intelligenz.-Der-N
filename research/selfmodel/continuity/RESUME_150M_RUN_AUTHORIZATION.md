# Controlled continuation: 109M to 150M

This research execution is deliberately separate from the historical 200M run.

## Authorized input

- Source workflow run: 49263970179
- Source artifact: 16757466623
- Source revision: `0303e85c3549d62546d05bba8d1ba40d28e4bd19`
- Baseline episode: 109,000,000
- Baseline checkpoint SHA-256: `01e0c495a110689fce4c87420a01e948a27952924575d543fa5bda136e2c3820`
- Reconstructed observer prefix SHA-256: `e66b97f362334ef78ef643a17f2c7224de56d58052d787f80293afa2f067dffd`
- Compiled binary SHA-256 recorded by the baseline manifest: `aed5509f98e8d00243234ce1248609f299165fb67a7d3d8acc8ab7107860407d`

## Fixed simulation settings

- Seed: 17
- Arm: `adaptive_damage`
- Damage interval: 1,000,000
- Maximum rounds per episode: 45
- Observer interval: 1,000,000
- Target: 150,000,000 episodes
- Checkpoint interval: 1,000,000

The runner verifies the checkpoint, archived snapshot, receipt, observer prefix, source revision, configuration and executable digest before it resumes. The baseline checkpoint is retained separately and checked again after the run.

## Interpretation boundary

The result is a **reconstructed continuation from a verified 109M baseline**. No historical 150M checkpoint SHA is currently available for a byte-for-byte comparison, so historical 150M equivalence remains **UNVERIFIED**. The observer prefix is newly reconstructed and is not the expired historical observer trace. This is a deterministic non-linguistic toy-agent simulation; it does not measure subjective experience or establish consciousness.
