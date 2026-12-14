# Replicated run launch record

The user explicitly authorized the multi-hour research run. The pre-registered eight-seed manifest is frozen in `REPLICATION_SEED_MANIFEST.md`.

Launch gates observed before this marker:
- C++ production build: PASS.
- Five C++ continuity/control regression executables: PASS.
- Python continuity suite: 23 tests, PASS.
- RNG-fork regression confirms identical per-replicate streams across matched arms and unchanged learned/model state.
- Historical 188M checkpoint byte identity remains UNVERIFIED.
- No PR or merge is authorized by this launch record.

The workflow is allowed to execute the 24 matched one-million-episode continuations and upload all receipts, checkpoints, observer logs and audits.
