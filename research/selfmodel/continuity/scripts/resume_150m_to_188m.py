#!/usr/bin/env python3
"""Resume the verified reconstructed 150M state through dense 187M-188M observation."""
from __future__ import annotations
import argparse, hashlib, json, shutil, subprocess
from pathlib import Path

EXPECTED_INPUT_SHA = "fe26766f7f7389341882bad6f63a8a85d2d1775ff07a30d46bc0adcf8ffc2215"
EXPECTED_OBSERVER_SHA = "075d9d1dc0cb4411c1f5282529d63157d1c95f0713b4aafb6149f2cc1a709c1f"
EXPECTED_BINARY_SHA = "aed5509f98e8d00243234ce1248609f299165fb67a7d3d8acc8ab7107860407d"
SOURCE_RUN_ID, SOURCE_ARTIFACT_ID = 49306251077, 16768233730
SOURCE_109M_RUN_ID, SOURCE_109M_ARTIFACT_ID = 49263970179, 16757466623
STAGES = ((187_000_000, 1_000_000), (187_500_000, 1_000), (188_000_000, 1_000))
ALLOWED_TARGETS = {150_000_000, *(target for target, _ in STAGES)}

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))

def write_json_atomic(path: Path, payload: dict) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temp.replace(path)

def validate_input(input_dir: Path, binary: Path) -> tuple[dict, dict]:
    manifest = read_json(input_dir / "manifest.json")
    resume_manifest = read_json(input_dir / "resume_150m_manifest.json")
    status = read_json(input_dir / "resume_status.json")
    receipt = read_json(input_dir / "receipt_150000000.json")
    if status.get("status") != "success":
        raise ValueError("150M resume status is not success")
    if manifest.get("kind") != "one_continuous_evolving_agent_triad_not_episode_clones":
        raise ValueError("150M input lineage kind mismatch")
    if (manifest.get("seed"), manifest.get("arm")) != (17, "adaptive_damage"):
        raise ValueError("150M input seed/arm mismatch")
    if manifest.get("damage_interval") != 1_000_000 or manifest.get("max_rounds") != 45:
        raise ValueError("150M input simulation config mismatch")
    if manifest["completed"][-1].get("episode") != 109_000_000:
        raise ValueError("expected original 109M manifest tail; do not silently trust its stale 150M tail")
    if resume_manifest.get("classification") != "reconstructed continuation from verified 109M baseline":
        raise ValueError("150M resume classification mismatch")
    if resume_manifest.get("historical_150m_checkpoint_match") != "UNVERIFIED":
        raise ValueError("historical 150M status must remain explicitly UNVERIFIED")
    config = resume_manifest.get("configuration", {})
    expected_config = {"seed":17,"arm":"adaptive_damage","damage_interval":1_000_000,
                       "max_rounds":45,"observer_every":1_000_000,"target_episodes":150_000_000}
    for key, value in expected_config.items():
        if config.get(key) != value:
            raise ValueError(f"150M resume config mismatch: {key}")
    result, summary = resume_manifest.get("result", {}), receipt.get("summary", {})
    if result.get("episodes_completed") != 150_000_000 or summary.get("episodes_completed") != 150_000_000:
        raise ValueError("150M receipt/result episode count mismatch")
    if (summary.get("seed"), summary.get("arm")) != (17, "adaptive_damage"):
        raise ValueError("150M receipt seed/arm mismatch")
    if summary.get("damage_interval") != 1_000_000 or summary.get("max_rounds") != 45:
        raise ValueError("150M receipt simulation config mismatch")
    if summary.get("subjective_experience_measured") is not False or summary.get("consciousness_inferred") is not False:
        raise ValueError("150M receipt interpretation boundary missing")
    if status.get("result_checkpoint_sha256") != EXPECTED_INPUT_SHA:
        raise ValueError("150M status checkpoint digest mismatch")
    if status.get("result_observer_sha256") != EXPECTED_OBSERVER_SHA:
        raise ValueError("150M status observer digest mismatch")
    digests = {
        "current_state.bin": sha256_file(input_dir/"current_state.bin"),
        "snapshots/state_150000000.bin": sha256_file(input_dir/"snapshots"/"state_150000000.bin"),
        "receipt.snapshot_sha256": receipt.get("snapshot_sha256"),
        "resume_manifest.checkpoint_sha256": result.get("checkpoint_sha256"),
        "hidden_observer.jsonl": sha256_file(input_dir/"hidden_observer.jsonl"),
        "receipt.observer_sha256": receipt.get("observer_sha256"),
        "resume_manifest.observer_sha256": result.get("observer_sha256"),
        "binary": sha256_file(binary),
    }
    expected = {
        "current_state.bin":EXPECTED_INPUT_SHA, "snapshots/state_150000000.bin":EXPECTED_INPUT_SHA,
        "receipt.snapshot_sha256":EXPECTED_INPUT_SHA, "resume_manifest.checkpoint_sha256":EXPECTED_INPUT_SHA,
        "hidden_observer.jsonl":EXPECTED_OBSERVER_SHA, "receipt.observer_sha256":EXPECTED_OBSERVER_SHA,
        "resume_manifest.observer_sha256":EXPECTED_OBSERVER_SHA, "binary":EXPECTED_BINARY_SHA,
    }
    for key, value in expected.items():
        if digests[key] != value:
            raise ValueError(f"150M preflight SHA mismatch for {key}: {digests[key]}")
    return manifest, receipt

def append_stage(manifest: dict, receipt: dict, target: int, previous: int) -> dict:
    if target not in ALLOWED_TARGETS:
        raise ValueError("target is not a registered control point")
    if manifest["completed"][-1].get("episode") != previous:
        raise ValueError("manifest previous checkpoint does not match stage input")
    summary = receipt.get("summary", {})
    if summary.get("episodes_completed") != target:
        raise ValueError("receipt does not match requested target episode")
    if receipt.get("schema") != "are-selfmodel-continuity-receipt-1":
        raise ValueError("unexpected continuity receipt schema")
    snapshot_sha, observer_sha = receipt.get("snapshot_sha256"), receipt.get("observer_sha256")
    if not snapshot_sha or not observer_sha:
        raise ValueError("receipt is missing checkpoint/observer digests")
    if any(item.get("episode") == target for item in manifest["completed"]):
        raise ValueError("duplicate checkpoint stage")
    manifest["completed"].append({
        "episode":target, "checkpoint_archive":f"snapshots/state_{target:09d}.bin",
        "checkpoint_sha256":snapshot_sha, "observer_sha256":observer_sha,
        "receipt":f"receipt_{target:09d}.json",
        "rolling_event_sha256":summary["rolling_event_sha256"],
        "stage_elapsed_seconds":summary["elapsed_seconds"],
        "agents":[{
            "name":agent["name"],"wins":agent["wins"],"losses":agent["losses"],
            "active_connections":agent["active_connections"],"damage_events":agent["damage_events"],
            "helped_by":agent["helped_by"],"harmed_by":agent["harmed_by"],
            "weights_sha256":agent["weights_sha256"],"mask_sha256":agent["mask_sha256"],
        } for agent in summary["agents"]],
    })
    manifest["stages"] = sorted(set(manifest.get("stages", []) + [target]))
    return manifest

def build_command(binary: Path, output_dir: Path, target: int, observer_every: int,
                  receipt_path: Path) -> list[str]:
    checkpoint = output_dir/"current_state.bin"
    return [str(binary),"--arm","adaptive_damage","--seed","17","--target-episodes",str(target),
            "--damage-interval","1000000","--max-rounds","45","--checkpoint-every","1000000",
            "--snapshot",str(checkpoint),"--resume",str(checkpoint),
            "--observer-log",str(output_dir/"hidden_observer.jsonl"),
            "--observe-every",str(observer_every),"--receipt",str(receipt_path)]

def run_resume(*, binary: Path, input_dir: Path, output_dir: Path,
               timeout_seconds: int = 12_600) -> dict:
    if output_dir.exists():
        raise ValueError(f"refusing to overwrite existing output directory: {output_dir}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(input_dir, output_dir)
    status_path = output_dir/"resume_188m_status.json"
    status = {
        "classification":"reconstructed continuation from verified 150M checkpoint",
        "status":"preflight_started","source_run_id":SOURCE_RUN_ID,"source_artifact_id":SOURCE_ARTIFACT_ID,
        "source_109m_run_id":SOURCE_109M_RUN_ID,"source_109m_artifact_id":SOURCE_109M_ARTIFACT_ID,
        "input_checkpoint_sha256":EXPECTED_INPUT_SHA,"historical_188m_checkpoint_match":"UNVERIFIED",
        "observer_sampling":[
            {"from_episode":150_000_000,"to_episode":187_000_000,"every":1_000_000},
            {"from_episode":187_000_000,"to_episode":188_000_000,"every":1_000},
        ],
    }
    write_json_atomic(status_path,status)
    try:
        manifest, receipt_150 = validate_input(output_dir,binary)
        manifest = append_stage(manifest,receipt_150,150_000_000,109_000_000)
        write_json_atomic(output_dir/"manifest.json",manifest)
        status["status"]="preflight_passed"
        write_json_atomic(status_path,status)
        previous=150_000_000
        for target,observer_every in STAGES:
            receipt_path=output_dir/f"receipt_{target:09d}.json"
            completed=subprocess.run(build_command(binary,output_dir,target,observer_every,receipt_path),
                                      capture_output=True,text=True,check=False,timeout=timeout_seconds)
            if completed.returncode:
                raise RuntimeError(f"stage {target} failed rc={completed.returncode}; "
                                   f"stdout={completed.stdout[-1500:]}; stderr={completed.stderr[-2500:]}")
            receipt=read_json(receipt_path)
            summary=receipt["summary"]
            if (summary.get("seed"),summary.get("arm")) != (17,"adaptive_damage"):
                raise ValueError(f"stage {target} seed/arm mismatch")
            if summary.get("damage_interval")!=1_000_000 or summary.get("max_rounds")!=45:
                raise ValueError(f"stage {target} simulation config mismatch")
            if summary.get("episodes_completed")!=target:
                raise ValueError(f"stage {target} episode count mismatch")
            if summary.get("subjective_experience_measured") is not False or summary.get("consciousness_inferred") is not False:
                raise ValueError(f"stage {target} interpretation boundary missing")
            checkpoint=output_dir/"current_state.bin"
            observer=output_dir/"hidden_observer.jsonl"
            if sha256_file(checkpoint)!=receipt["snapshot_sha256"]:
                raise ValueError(f"stage {target} current checkpoint SHA mismatch")
            if sha256_file(observer)!=receipt["observer_sha256"]:
                raise ValueError(f"stage {target} observer SHA mismatch")
            archive=output_dir/"snapshots"/f"state_{target:09d}.bin"
            shutil.copyfile(checkpoint,archive)
            if sha256_file(archive)!=receipt["snapshot_sha256"]:
                raise ValueError(f"stage {target} archived checkpoint SHA mismatch")
            manifest=append_stage(manifest,receipt,target,previous)
            write_json_atomic(output_dir/"manifest.json",manifest)
            previous=target
            status.update({"last_completed_episode":target,"last_checkpoint_sha256":receipt["snapshot_sha256"],
                           "last_observer_sha256":receipt["observer_sha256"],"status":"stage_completed"})
            write_json_atomic(status_path,status)
            print("STAGE_OK",target,"checkpoint_sha256",receipt["snapshot_sha256"],
                  "observer_sha256",receipt["observer_sha256"],
                  "rolling_event_sha256",summary["rolling_event_sha256"],flush=True)

        if sha256_file(output_dir/"snapshots"/"state_150000000.bin")!=EXPECTED_INPUT_SHA:
            raise ValueError("archived 150M baseline changed during continuation")
        final_receipt=read_json(output_dir/"receipt_188000000.json")
        observer_path=output_dir/"hidden_observer.jsonl"
        observer_lines=sum(1 for _ in observer_path.open(encoding="utf-8"))
        dense_lines=0
        with observer_path.open(encoding="utf-8") as stream:
            for line in stream:
                item=json.loads(line)
                if 187_000_000<=item.get("episode",-1)<188_000_000:
                    dense_lines+=1
        result={
            "schema":"are-selfmodel-resume-manifest-188m-v1",
            "classification":"reconstructed continuation from verified 150M checkpoint",
            "source":{"workflow_run_id":SOURCE_RUN_ID,"artifact_id":SOURCE_ARTIFACT_ID,
                      "source_150m_checkpoint_sha256":EXPECTED_INPUT_SHA,
                      "source_150m_observer_sha256":EXPECTED_OBSERVER_SHA,
                      "binary_sha256":EXPECTED_BINARY_SHA},
            "configuration":{"seed":17,"arm":"adaptive_damage","damage_interval":1_000_000,
                             "max_rounds":45,"checkpoints":[150_000_000,187_000_000,187_500_000,188_000_000]},
            "result":{"episodes_completed":188_000_000,
                      "checkpoint_sha256":final_receipt["snapshot_sha256"],
                      "observer_sha256":final_receipt["observer_sha256"],
                      "rolling_event_sha256":final_receipt["summary"]["rolling_event_sha256"],
                      "observer_total_lines":observer_lines,"observer_lines_187m_to_188m":dense_lines,
                      "control_point_count":4,
                      "checkpoint_snapshots":[{"episode":e["episode"],"sha256":e["checkpoint_sha256"]}
                         for e in manifest["completed"] if e["episode"] in ALLOWED_TARGETS]},
            "historical_188m_checkpoint_match":"UNVERIFIED",
            "subjective_experience_measured":False,"consciousness_inferred":False,
        }
        write_json_atomic(output_dir/"resume_188m_manifest.json",result)
        status.update({"status":"success","last_completed_episode":188_000_000,
                       "result_checkpoint_sha256":final_receipt["snapshot_sha256"],
                       "result_observer_sha256":final_receipt["observer_sha256"]})
        write_json_atomic(status_path,status)
        print("RESUME_188M_SUCCESS",json.dumps(result["result"],sort_keys=True),flush=True)
        return result
    except Exception as exc:
        status.update({"status":"failed","error":str(exc)})
        write_json_atomic(status_path,status)
        raise

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",type=Path,required=True)
    parser.add_argument("--input-dir",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--timeout-seconds",type=int,default=12_600)
    args=parser.parse_args()
    run_resume(binary=args.binary,input_dir=args.input_dir,output_dir=args.output_dir,
               timeout_seconds=args.timeout_seconds)

if __name__=="__main__":
    main()
