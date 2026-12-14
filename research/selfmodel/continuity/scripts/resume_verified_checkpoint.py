#!/usr/bin/env python3
"""Resume the 109M SHA-verified state and preserve the new 150M result."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


EXPECTED_INPUT_SHA = "01e0c495a110689fce4c87420a01e948a27952924575d543fa5bda136e2c3820"
EXPECTED_BINARY_SHA = "aed5509f98e8d00243234ce1248609f299165fb67a7d3d8acc8ab7107860407d"
EXPECTED_OBSERVER_SHA = "e66b97f362334ef78ef643a17f2c7224de56d58052d787f80293afa2f067dffd"
SOURCE_COMMIT = "0303e85c3549d62546d05bba8d1ba40d28e4bd19"
SOURCE_RUN_ID = 49263970179
SOURCE_ARTIFACT_ID = 16757466623


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_input(input_dir: Path, binary: Path) -> tuple[dict, dict]:
    manifest = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
    receipt = json.loads((input_dir / "receipt_109000000.json").read_text(encoding="utf-8"))
    latest = manifest["completed"][-1]
    expected_config = {
        "seed": 17,
        "arm": "adaptive_damage",
        "damage_interval": 1_000_000,
        "max_rounds": 45,
        "sample_every": 1_000_000,
    }
    for key, value in expected_config.items():
        if manifest.get(key) != value:
            raise ValueError(f"input manifest config mismatch: {key}")
    if manifest.get("source_commit") != SOURCE_COMMIT:
        raise ValueError("input source commit mismatch")
    if manifest.get("kind") != "one_continuous_evolving_agent_triad_not_episode_clones":
        raise ValueError("input lineage kind mismatch")
    if latest.get("episode") != 109_000_000:
        raise ValueError("input manifest is not the 109M checkpoint")
    if receipt["summary"].get("episodes_completed") != 109_000_000:
        raise ValueError("input receipt is not the 109M checkpoint")
    if receipt["summary"].get("seed") != 17 or receipt["summary"].get("arm") != "adaptive_damage":
        raise ValueError("input receipt seed/arm mismatch")
    if receipt["summary"].get("damage_interval") != 1_000_000 or receipt["summary"].get("max_rounds") != 45:
        raise ValueError("input receipt simulation config mismatch")

    current = input_dir / "current_state.bin"
    archived = input_dir / "snapshots" / "state_109000000.bin"
    observer = input_dir / "hidden_observer.jsonl"
    actual = {
        "current_state.bin": sha256_file(current),
        "snapshots/state_109000000.bin": sha256_file(archived),
        "receipt.snapshot_sha256": receipt.get("snapshot_sha256"),
        "manifest.checkpoint_sha256": latest.get("checkpoint_sha256"),
        "hidden_observer.jsonl": sha256_file(observer),
        "receipt.observer_sha256": receipt.get("observer_sha256"),
        "manifest.observer_sha256": latest.get("observer_sha256"),
        "binary": sha256_file(binary),
    }
    expected = {
        "current_state.bin": EXPECTED_INPUT_SHA,
        "snapshots/state_109000000.bin": EXPECTED_INPUT_SHA,
        "receipt.snapshot_sha256": EXPECTED_INPUT_SHA,
        "manifest.checkpoint_sha256": EXPECTED_INPUT_SHA,
        "hidden_observer.jsonl": EXPECTED_OBSERVER_SHA,
        "receipt.observer_sha256": EXPECTED_OBSERVER_SHA,
        "manifest.observer_sha256": EXPECTED_OBSERVER_SHA,
        "binary": EXPECTED_BINARY_SHA,
    }
    for key, value in expected.items():
        if actual[key] != value:
            raise ValueError(f"preflight SHA mismatch for {key}: {actual[key]}")
    return manifest, receipt


def append_result_to_manifest(manifest: dict, receipt: dict) -> dict:
    """Append the verified final checkpoint to the canonical serial-history manifest."""
    summary = receipt["summary"]
    episode = int(summary["episodes_completed"])
    if episode != 150_000_000:
        raise ValueError("manifest extension requires the verified 150M receipt")
    if manifest["completed"][-1]["episode"] != 109_000_000:
        raise ValueError("manifest extension requires the preserved 109M baseline as latest entry")
    if any(item.get("episode") == episode for item in manifest["completed"]):
        raise ValueError("150M manifest entry already exists")
    manifest["completed"].append({
        "episode": episode,
        "checkpoint_archive": "snapshots/state_150000000.bin",
        "checkpoint_sha256": receipt["snapshot_sha256"],
        "observer_sha256": receipt["observer_sha256"],
        "receipt": "receipt_150000000.json",
        "rolling_event_sha256": summary["rolling_event_sha256"],
        "stage_elapsed_seconds": summary["elapsed_seconds"],
        "agents": [{
            "name": agent["name"],
            "wins": agent["wins"],
            "losses": agent["losses"],
            "active_connections": agent["active_connections"],
            "damage_events": agent["damage_events"],
            "helped_by": agent["helped_by"],
            "harmed_by": agent["harmed_by"],
            "weights_sha256": agent["weights_sha256"],
            "mask_sha256": agent["mask_sha256"],
        } for agent in summary["agents"]],
    })
    return manifest


def run_resume(*, binary: Path, input_dir: Path, output_dir: Path,
               target_episodes: int = 150_000_000, timeout_seconds: int = 12_600) -> dict:
    if target_episodes != 150_000_000:
        raise ValueError("this controlled run is fixed at 150,000,000 episodes")
    if output_dir.exists():
        raise ValueError(f"refusing to overwrite existing output directory: {output_dir}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(input_dir, output_dir)
    status_path = output_dir / "resume_status.json"
    status = {
        "classification": "reconstructed continuation from verified 109M baseline",
        "status": "preflight_started",
        "source_run_id": SOURCE_RUN_ID,
        "source_artifact_id": SOURCE_ARTIFACT_ID,
        "source_commit": SOURCE_COMMIT,
        "expected_109m_checkpoint_sha256": EXPECTED_INPUT_SHA,
        "historical_150m_checkpoint_match": "UNVERIFIED",
    }
    status_path.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        manifest, input_receipt = validate_input(output_dir, binary)
        status["status"] = "preflight_passed"
        status_path.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        checkpoint = output_dir / "current_state.bin"
        observer = output_dir / "hidden_observer.jsonl"
        receipt_path = output_dir / "receipt_150000000.json"
        command = [
            str(binary), "--arm", "adaptive_damage", "--seed", "17",
            "--target-episodes", str(target_episodes), "--damage-interval", "1000000",
            "--max-rounds", "45", "--checkpoint-every", "1000000",
            "--snapshot", str(checkpoint), "--resume", str(checkpoint),
            "--observer-log", str(observer), "--observe-every", "1000000",
            "--receipt", str(receipt_path),
        ]
        completed = subprocess.run(command, capture_output=True, text=True,
                                   check=False, timeout=timeout_seconds)
        if completed.returncode:
            raise RuntimeError(
                f"continuation failed rc={completed.returncode}; "
                f"stdout={completed.stdout[-1500:]}; stderr={completed.stderr[-2500:]}"
            )
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        summary = receipt["summary"]
        if summary.get("episodes_completed") != target_episodes:
            raise ValueError("final receipt episode count mismatch")
        if summary.get("seed") != 17 or summary.get("arm") != "adaptive_damage":
            raise ValueError("final receipt seed/arm mismatch")
        if summary.get("damage_interval") != 1_000_000 or summary.get("max_rounds") != 45:
            raise ValueError("final receipt config mismatch")
        if sha256_file(checkpoint) != receipt.get("snapshot_sha256"):
            raise ValueError("final checkpoint and receipt SHA differ")
        if sha256_file(observer) != receipt.get("observer_sha256"):
            raise ValueError("final observer and receipt SHA differ")
        if sha256_file(output_dir / "snapshots" / "state_109000000.bin") != EXPECTED_INPUT_SHA:
            raise ValueError("archived 109M baseline changed during continuation")

        shutil.copyfile(checkpoint, output_dir / "snapshots" / "state_150000000.bin")
        if sha256_file(output_dir / "snapshots" / "state_150000000.bin") != receipt["snapshot_sha256"]:
            raise ValueError("archived 150M checkpoint SHA mismatch")
        manifest = append_result_to_manifest(manifest, receipt)
        (output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        result = {
            "schema": "are-selfmodel-resume-manifest-1",
            "classification": "reconstructed continuation from verified 109M baseline",
            "source": {
                "workflow_run_id": SOURCE_RUN_ID,
                "artifact_id": SOURCE_ARTIFACT_ID,
                "source_commit": SOURCE_COMMIT,
                "input_checkpoint_sha256": EXPECTED_INPUT_SHA,
                "input_observer_sha256": EXPECTED_OBSERVER_SHA,
                "binary_sha256": EXPECTED_BINARY_SHA,
            },
            "configuration": {
                "seed": 17, "arm": "adaptive_damage", "damage_interval": 1_000_000,
                "max_rounds": 45, "observer_every": 1_000_000,
                "target_episodes": target_episodes,
            },
            "result": {
                "episodes_completed": summary["episodes_completed"],
                "checkpoint_sha256": receipt["snapshot_sha256"],
                "observer_sha256": receipt["observer_sha256"],
                "rolling_event_sha256": summary["rolling_event_sha256"],
                "receipt": receipt_path.name,
                "snapshot": "snapshots/state_150000000.bin",
            },
            "historical_150m_checkpoint_match": "UNVERIFIED",
            "observer_provenance_note": (
                "The 109M observer prefix is the newly reconstructed 763-line trace "
                "with SHA256 e66b97f3..., not the expired historical observer trace. "
                "The 109M binary checkpoint itself matches the historical SHA exactly."
            ),
            "source_manifest_kind": manifest["kind"],
            "input_109m_rolling_event_sha256": input_receipt["summary"]["rolling_event_sha256"],
        }
        (output_dir / "resume_150m_manifest.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        status["status"] = "success"
        status["result_checkpoint_sha256"] = receipt["snapshot_sha256"]
        status["result_observer_sha256"] = receipt["observer_sha256"]
        status_path.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("RESUME_150M_SUCCESS", json.dumps(result["result"], sort_keys=True))
        return result
    except Exception as exc:
        status["status"] = "failed"
        status["error"] = str(exc)
        status_path.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--target-episodes", type=int, default=150_000_000)
    parser.add_argument("--timeout-seconds", type=int, default=12_600)
    args = parser.parse_args()
    run_resume(binary=args.binary, input_dir=args.input_dir, output_dir=args.output_dir,
               target_episodes=args.target_episodes, timeout_seconds=args.timeout_seconds)


if __name__ == "__main__":
    main()
