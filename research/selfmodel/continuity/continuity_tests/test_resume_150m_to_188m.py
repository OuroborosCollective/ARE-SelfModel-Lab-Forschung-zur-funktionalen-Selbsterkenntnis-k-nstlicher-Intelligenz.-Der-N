from __future__ import annotations
import hashlib, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import resume_150m_to_188m as module

class Resume150MTo188MTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name); self.input=self.root/"input"
        (self.input/"snapshots").mkdir(parents=True)
        self.binary=self.root/"triad_continuous"
        self.checkpoint=b"verified 150m checkpoint fixture"
        self.observer=b"verified 150m observer fixture\n"
        self.binary.write_bytes(b"compiled binary fixture")
        self.checkpoint_sha=hashlib.sha256(self.checkpoint).hexdigest()
        self.observer_sha=hashlib.sha256(self.observer).hexdigest()
        self.binary_sha=hashlib.sha256(self.binary.read_bytes()).hexdigest()
        (self.input/"current_state.bin").write_bytes(self.checkpoint)
        (self.input/"snapshots"/"state_150000000.bin").write_bytes(self.checkpoint)
        (self.input/"snapshots"/"state_109000000.bin").write_bytes(b"109m baseline")
        (self.input/"hidden_observer.jsonl").write_bytes(self.observer)
        self.original=(module.EXPECTED_INPUT_SHA,module.EXPECTED_OBSERVER_SHA,module.EXPECTED_BINARY_SHA)
        module.EXPECTED_INPUT_SHA=self.checkpoint_sha
        module.EXPECTED_OBSERVER_SHA=self.observer_sha
        module.EXPECTED_BINARY_SHA=self.binary_sha
        self.manifest={"schema":"are-selfmodel-serial-history-1",
          "kind":"one_continuous_evolving_agent_triad_not_episode_clones","seed":17,
          "arm":"adaptive_damage","damage_interval":1_000_000,"max_rounds":45,
          "completed":[{"episode":109_000_000}],"stages":[1_000_000,109_000_000]}
        self.receipt=self.make_receipt(150_000_000,self.checkpoint_sha,self.observer_sha)
        self.resume_manifest={"classification":"reconstructed continuation from verified 109M baseline",
          "historical_150m_checkpoint_match":"UNVERIFIED",
          "configuration":{"seed":17,"arm":"adaptive_damage","damage_interval":1_000_000,
            "max_rounds":45,"observer_every":1_000_000,"target_episodes":150_000_000},
          "result":{"episodes_completed":150_000_000,"checkpoint_sha256":self.checkpoint_sha,
            "observer_sha256":self.observer_sha}}
        self.status={"status":"success","result_checkpoint_sha256":self.checkpoint_sha,
          "result_observer_sha256":self.observer_sha}
        self.write_input()
    def tearDown(self):
        module.EXPECTED_INPUT_SHA,module.EXPECTED_OBSERVER_SHA,module.EXPECTED_BINARY_SHA=self.original
        self.temp.cleanup()
    def make_receipt(self,episode,checkpoint_sha,observer_sha):
        return {"schema":"are-selfmodel-continuity-receipt-1",
          "summary":{"episodes_completed":episode,"seed":17,"arm":"adaptive_damage",
            "damage_interval":1_000_000,"max_rounds":45,"rolling_event_sha256":f"rolling-{episode}",
            "elapsed_seconds":30.0,"subjective_experience_measured":False,"consciousness_inferred":False,
            "agents":[{"name":"Gross_A","wins":1,"losses":episode-1,"active_connections":102,
              "damage_events":150,"helped_by":[0,260,5431],"harmed_by":[0,1604136984,798136460],
              "weights_sha256":"weights","mask_sha256":"mask"}]},
          "snapshot_sha256":checkpoint_sha,"observer_sha256":observer_sha}
    def write_input(self):
        for name,value in [("manifest.json",self.manifest),("resume_150m_manifest.json",self.resume_manifest),
                           ("resume_status.json",self.status),("receipt_150000000.json",self.receipt)]:
            (self.input/name).write_text(json.dumps(value),encoding="utf-8")
    def test_accepts_verified_150m_input_and_legacy_109m_manifest_tail(self):
        manifest,receipt=module.validate_input(self.input,self.binary)
        self.assertEqual(manifest["completed"][-1]["episode"],109_000_000)
        self.assertEqual(receipt["summary"]["episodes_completed"],150_000_000)
    def test_rejects_changed_150m_checkpoint(self):
        (self.input/"current_state.bin").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"current_state.bin"): module.validate_input(self.input,self.binary)
    def test_rejects_changed_observer(self):
        (self.input/"hidden_observer.jsonl").write_bytes(b"changed observer")
        with self.assertRaisesRegex(ValueError,"hidden_observer.jsonl"): module.validate_input(self.input,self.binary)
    def test_rejects_incorrect_binary(self):
        self.binary.write_bytes(b"different binary")
        with self.assertRaisesRegex(ValueError,"binary"): module.validate_input(self.input,self.binary)
    def test_rejects_non_success_input_status(self):
        self.status["status"]="failed"; self.write_input()
        with self.assertRaisesRegex(ValueError,"status"): module.validate_input(self.input,self.binary)
    def test_rejects_historical_equivalence_claim(self):
        self.resume_manifest["historical_150m_checkpoint_match"]="MATCHED"; self.write_input()
        with self.assertRaisesRegex(ValueError,"UNVERIFIED"): module.validate_input(self.input,self.binary)
    def test_stage_command_uses_absolute_target_and_same_checkpoint_for_resume(self):
        command=module.build_command(self.binary,self.root,187_000_000,1_000_000,self.root/"receipt.json")
        self.assertIn("187000000",command)
        self.assertEqual(command[command.index("--snapshot")+1],command[command.index("--resume")+1])
        self.assertEqual(command[command.index("--observe-every")+1],"1000000")
    def test_manifest_stages_are_appended_monotonically(self):
        manifest=json.loads(json.dumps(self.manifest))
        module.append_stage(manifest,self.make_receipt(150_000_000,"sha150","obs150"),150_000_000,109_000_000)
        updated=module.append_stage(manifest,self.make_receipt(187_000_000,"sha187","obs187"),187_000_000,150_000_000)
        self.assertEqual([x["episode"] for x in updated["completed"][-2:]], [150_000_000,187_000_000])
        self.assertEqual(updated["completed"][-1]["checkpoint_sha256"],"sha187")
    def test_manifest_rejects_out_of_order_or_unregistered_stage(self):
        with self.assertRaisesRegex(ValueError,"previous checkpoint"):
            module.append_stage(self.manifest,self.make_receipt(187_000_000,"a","b"),187_000_000,150_000_000)
        with self.assertRaisesRegex(ValueError,"registered control point"):
            module.append_stage(self.manifest,self.make_receipt(186_000_000,"a","b"),186_000_000,109_000_000)

if __name__=="__main__": unittest.main()
