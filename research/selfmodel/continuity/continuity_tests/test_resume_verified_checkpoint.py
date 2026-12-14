from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from resume_verified_checkpoint import append_result_to_manifest, validate_input


class ResumePreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.input = self.root / "input"
        (self.input / "snapshots").mkdir(parents=True)
        self.binary = self.root / "triad_continuous"
        self.binary.write_bytes(b"expected compiled binary")
        self.checkpoint = b"historical 109m checkpoint bytes"
        self.observer = b"reconstructed observer prefix"
        (self.input / "current_state.bin").write_bytes(self.checkpoint)
        (self.input / "snapshots" / "state_109000000.bin").write_bytes(self.checkpoint)
        (self.input / "hidden_observer.jsonl").write_bytes(self.observer)
        checkpoint_sha = hashlib.sha256(self.checkpoint).hexdigest()
        observer_sha = hashlib.sha256(self.observer).hexdigest()
        binary_sha = hashlib.sha256(self.binary.read_bytes()).hexdigest()
        # Test fixtures use the validator's fixed expected constants via patching.
        import resume_verified_checkpoint as module
        self.original = (module.EXPECTED_INPUT_SHA, module.EXPECTED_OBSERVER_SHA,
                         module.EXPECTED_BINARY_SHA)
        module.EXPECTED_INPUT_SHA = checkpoint_sha
        module.EXPECTED_OBSERVER_SHA = observer_sha
        module.EXPECTED_BINARY_SHA = binary_sha
        self.module = module
        self.manifest = {
            "schema": "are-selfmodel-serial-history-1",
            "kind": "one_continuous_evolving_agent_triad_not_episode_clones",
            "source_commit": module.SOURCE_COMMIT,
            "seed": 17, "arm": "adaptive_damage", "damage_interval": 1000000,
            "max_rounds": 45, "sample_every": 1000000,
            "completed": [{
                "episode": 109000000,
                "checkpoint_sha256": checkpoint_sha,
                "observer_sha256": observer_sha,
            }],
        }
        self.receipt = {
            "summary": {
                "episodes_completed": 109000000, "seed": 17,
                "arm": "adaptive_damage", "damage_interval": 1000000,
                "max_rounds": 45, "rolling_event_sha256": "fixture",
            },
            "snapshot_sha256": checkpoint_sha,
            "observer_sha256": observer_sha,
        }
        (self.input / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        (self.input / "receipt_109000000.json").write_text(json.dumps(self.receipt), encoding="utf-8")

    def tearDown(self):
        self.module.EXPECTED_INPUT_SHA, self.module.EXPECTED_OBSERVER_SHA, self.module.EXPECTED_BINARY_SHA = self.original
        self.temp.cleanup()

    def test_accepts_matching_checkpoint_observer_and_binary(self):
        manifest, receipt = validate_input(self.input, self.binary)
        self.assertEqual(manifest["completed"][-1]["episode"], 109000000)
        self.assertEqual(receipt["summary"]["episodes_completed"], 109000000)


    def test_appends_verified_150m_result_to_canonical_manifest(self):
        manifest = json.loads(json.dumps(self.manifest))
        receipt = {
            "summary": {
                "episodes_completed": 150000000,
                "rolling_event_sha256": "rolling-150m",
                "elapsed_seconds": 3600.0,
                "agents": [{
                    "name": "Gross_A", "wins": 7, "losses": 149999993,
                    "active_connections": 102, "damage_events": 150,
                    "helped_by": [0, 260, 5431], "harmed_by": [0, 1604136984, 798136460],
                    "weights_sha256": "weights", "mask_sha256": "mask",
                }],
            },
            "snapshot_sha256": "checkpoint-150m",
            "observer_sha256": "observer-150m",
        }
        updated = append_result_to_manifest(manifest, receipt)
        self.assertEqual(updated["completed"][-1]["episode"], 150000000)
        self.assertEqual(updated["completed"][-1]["checkpoint_sha256"], "checkpoint-150m")
        self.assertEqual(updated["completed"][-1]["observer_sha256"], "observer-150m")

    def test_rejects_non_150m_manifest_extension(self):
        with self.assertRaisesRegex(ValueError, "150M receipt"):
            append_result_to_manifest(self.manifest, {"summary": {"episodes_completed": 140000000}})

    def test_rejects_modified_checkpoint_bytes(self):
        (self.input / "current_state.bin").write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "current_state.bin"):
            validate_input(self.input, self.binary)

    def test_rejects_observer_prefix_mismatch(self):
        (self.input / "hidden_observer.jsonl").write_bytes(b"altered observer")
        with self.assertRaisesRegex(ValueError, "hidden_observer.jsonl"):
            validate_input(self.input, self.binary)

    def test_rejects_simulation_configuration_drift(self):
        self.manifest["damage_interval"] = 500000
        (self.input / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "damage_interval"):
            validate_input(self.input, self.binary)


if ( __name__ == "__main__" ):
    unittest.main()
