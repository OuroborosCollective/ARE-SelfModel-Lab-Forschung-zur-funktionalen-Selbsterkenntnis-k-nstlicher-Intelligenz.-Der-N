#!/usr/bin/env python3
"""Run matched baseline, frozen-learning and single-ablation arms from the verified 188M checkpoint."""
# All arms start from the same immutable 188M bytes; the planner is read-only.
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

SOURCE_RUN_ID = 49349852405
SOURCE_ARTIFACT_ID = 16792326087
SOURCE_CHECKPOINT_SHA256 = "bd3c9d5b70dcd9cde08d0516718ee94fa68f6ef512ae2cdf9408ff9943f234cc"
SOURCE_OBSERVER_SHA256 = "9dbcd8d748706fb0dfee4f20c50b221a8e0767d4513bd47350e8e76a4ea7dab1"
SOURCE_EPISODES = 188_000_000
TARGET_EPISODES = 189_000_000
SEED = 17
DAMAGE_INTERVAL = 1_000_000
MAX_ROUNDS = 45
OBSERVER_EVERY = 1_000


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


def validate_source(input_dir: Path) -> tuple[dict, dict]:
    manifest = read_json(input_dir / "resume_188m_manifest.json")
    status = read_json(input_dir / "resume_188m_status.json")
    receipt = read_json(input_dir / "receipt_188000000.json")
    checkpoint = input_dir / "current_state.bin"
    observer = input_dir / "hidden_observer.jsonl"
    if status.get("status") != "success":
        raise ValueError("188M source status is not success")
    if manifest.get("classification") != "reconstructed continuation from verified 150M checkpoint":
        raise ValueError("188M source lineage classification mismatch")
    if manifest.get("historical_188m_checkpoint_match") != "UNVERIFIED":
        raise ValueError("historical 188M status must remain UNVERIFIED")
    result = manifest.get("result", {})
    summary = receipt.get("summary", {})
    if result.get("episodes_completed") != SOURCE_EPISODES or summary.get("episodes_completed") != SOURCE_EPISODES:
        raise ValueError("source receipt does not identify exactly 188M episodes")
    if (summary.get("seed"), summary.get("arm")) != (SEED, "adaptive_damage"):
        raise ValueError("source seed/arm mismatch")
    if summary.get("damage_interval") != DAMAGE_INTERVAL or summary.get("max_rounds") != MAX_ROUNDS:
        raise ValueError("source simulation configuration mismatch")
    if summary.get("subjective_experience_measured") is not False or summary.get("consciousness_inferred") is not False:
        raise ValueError("source interpretation boundary missing")
    if sha256_file(checkpoint) != SOURCE_CHECKPOINT_SHA256:
        raise ValueError("188M checkpoint SHA-256 mismatch")
    if sha256_file(observer) != SOURCE_OBSERVER_SHA256:
        raise ValueError("188M observer SHA-256 mismatch")
    if status.get("result_checkpoint_sha256") != SOURCE_CHECKPOINT_SHA256:
        raise ValueError("188M status checkpoint digest mismatch")
    if status.get("result_observer_sha256") != SOURCE_OBSERVER_SHA256:
        raise ValueError("188M status observer digest mismatch")
    if result.get("checkpoint_sha256") != SOURCE_CHECKPOINT_SHA256 or result.get("observer_sha256") != SOURCE_OBSERVER_SHA256:
        raise ValueError("188M manifest digest mismatch")
    return manifest, receipt


def base_command(binary: Path, source: Path, out: Path, receipt: Path, replicate_seed: int | None = None) -> list[str]:
    return [
        str(binary), "--arm", "adaptive_damage", "--seed", str(SEED),
        "--target-episodes", str(TARGET_EPISODES), "--damage-interval", str(DAMAGE_INTERVAL),
        "--max-rounds", str(MAX_ROUNDS), "--checkpoint-every", str(TARGET_EPISODES - SOURCE_EPISODES),
        "--snapshot", str(out / "current_state.bin"), "--resume", str(source),
        "--observer-log", str(out / "observer.jsonl"), "--observe-every", str(OBSERVER_EVERY),
        "--receipt", str(receipt),
    ] + (["--replicate-seed", str(replicate_seed)] if replicate_seed is not None else [])


def run_command(command: list[str], timeout_seconds: int) -> str:
    completed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=timeout_seconds)
    if completed.returncode:
        raise RuntimeError(
            f"control command failed rc={completed.returncode}; "
            f"stdout={completed.stdout[-2000:]}; stderr={completed.stderr[-3000:]}"
        )
    return completed.stdout + completed.stderr


def validate_arm(name: str, receipt_path: Path, out: Path, source_receipt: dict,
                 plan: dict | None, binary_sha: str, expected_replicate_seed: int | None = None) -> dict:
    receipt = read_json(receipt_path)
    summary = receipt.get("summary", {})
    if summary.get("episodes_completed") != TARGET_EPISODES:
        raise ValueError(f"{name} did not reach 189M episodes")
    if (summary.get("seed"), summary.get("arm")) != (SEED, "adaptive_damage"):
        raise ValueError(f"{name} seed/arm mismatch")
    if summary.get("damage_interval") != DAMAGE_INTERVAL or summary.get("max_rounds") != MAX_ROUNDS:
        raise ValueError(f"{name} simulation configuration mismatch")
    if summary.get("subjective_experience_measured") is not False or summary.get("consciousness_inferred") is not False:
        raise ValueError(f"{name} interpretation boundary missing")
    if expected_replicate_seed is not None:
        if summary.get("replicate_seed") != expected_replicate_seed or summary.get("continuation_rng_forked") is not True:
            raise ValueError(f"{name} continuation RNG fork receipt mismatch")
        if not isinstance(summary.get("continuation_rng_sha256"), str) or len(summary["continuation_rng_sha256"]) != 64:
            raise ValueError(f"{name} continuation RNG digest missing")
    expected_frozen = name == "frozen_learning"
    if summary.get("learning_frozen_after_resume") is not expected_frozen:
        raise ValueError(f"{name} learning-freeze receipt mismatch")
    checkpoint_sha = sha256_file(out / "current_state.bin")
    observer_sha = sha256_file(out / "observer.jsonl")
    if checkpoint_sha != receipt.get("snapshot_sha256"):
        raise ValueError(f"{name} checkpoint receipt SHA mismatch")
    if observer_sha != receipt.get("observer_sha256"):
        raise ValueError(f"{name} observer receipt SHA mismatch")

    source_agents = source_receipt["summary"]["agents"]
    final_agents = summary["agents"]
    if name == "frozen_learning":
        for before, after in zip(source_agents, final_agents):
            if after["weights_sha256"] != before["weights_sha256"]:
                raise ValueError("frozen-learning arm changed a policy weight")
            if after["updates"] != before["updates"]:
                raise ValueError("frozen-learning arm incremented learning updates")
    elif name == "baseline":
        if not any(after["weights_sha256"] != before["weights_sha256"]
                   for before, after in zip(source_agents, final_agents)):
            raise ValueError("baseline did not change any policy weights")
    elif name == "single_ablation":
        ablation = summary.get("ablation", {})
        if not ablation.get("applied") or plan is None:
            raise ValueError("ablation receipt or preflight plan missing")
        for key in ("agent", "layer", "row", "col"):
            if ablation.get(key) != plan.get(key):
                raise ValueError(f"ablation target changed: {key}")
        if ablation.get("weights_sha256_before") != plan.get("weights_sha256_before"):
            raise ValueError("ablation pre-weight digest differs from the preflight plan")
        if ablation.get("mask_sha256_before") != plan.get("mask_sha256_before"):
            raise ValueError("ablation pre-mask digest differs from the preflight plan")
        if ablation.get("mask_sha256_after") == ablation.get("mask_sha256_before"):
            raise ValueError("ablation did not change the selected agent mask")

    audit_path = out / "observer_audit.json"
    run_command([
        "python", "research/selfmodel/continuity/continuity_tests/audit_observer.py",
        str(out / "observer.jsonl"), "--output", str(audit_path),
    ], 300)
    audit = read_json(audit_path)
    if audit.get("observer_passive_only") is not True:
        raise ValueError(f"{name} observer audit did not confirm passive-only behavior")
    return {
        "name": name,
        "episodes_completed": summary["episodes_completed"],
        "wins": summary["wins"],
        "draws": summary["draws"],
        "rounds": summary["rounds"],
        "total_actions": summary["total_actions"],
        "rolling_event_sha256": summary["rolling_event_sha256"],
        "checkpoint_sha256": checkpoint_sha,
        "observer_sha256": observer_sha,
        "observer_audit": audit,
        "agents": final_agents,
        "learning_frozen_after_resume": expected_frozen,
        "ablation": summary.get("ablation", {"applied": False}),
        "binary_sha256": binary_sha,
        "replicate_seed": summary.get("replicate_seed", 0),
        "continuation_rng_sha256": summary.get("continuation_rng_sha256", ""),
    }


def run_experiment(*, binary: Path, input_dir: Path, output_dir: Path,
                   timeout_seconds: int = 3600) -> dict:
    if output_dir.exists():
        raise ValueError(f"refusing to overwrite existing output directory: {output_dir}")
    source_manifest, source_receipt = validate_source(input_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    shutil.copytree(input_dir, output_dir / "input_188m")
    source_checkpoint = output_dir / "input_188m" / "current_state.bin"
    binary_sha = sha256_file(binary)
    status_path = output_dir / "control_status.json"
    status = {
        "schema": "are-selfmodel-causal-controls-status-1",
        "status": "preflight_passed",
        "source_run_id": SOURCE_RUN_ID,
        "source_artifact_id": SOURCE_ARTIFACT_ID,
        "source_checkpoint_sha256": SOURCE_CHECKPOINT_SHA256,
        "binary_sha256": binary_sha,
        "target_episodes": TARGET_EPISODES,
    }
    write_json_atomic(status_path, status)

    plan_command = [
        str(binary), "--plan-ablation", "--arm", "adaptive_damage", "--seed", str(SEED),
        "--target-episodes", str(TARGET_EPISODES), "--damage-interval", str(DAMAGE_INTERVAL),
        "--max-rounds", str(MAX_ROUNDS), "--checkpoint-every", str(TARGET_EPISODES - SOURCE_EPISODES),
        "--resume", str(source_checkpoint),
    ]
    plan_output = run_command(plan_command, 300).strip().splitlines()
    plan = json.loads(plan_output[-1])
    if plan.get("schema") != "are-selfmodel-ablation-plan-1":
        raise ValueError("unexpected ablation plan schema")
    if plan.get("agent") not in (0, 1, 2) or plan.get("layer") not in ("w1", "w2"):
        raise ValueError("ablation plan target invalid")
    if not isinstance(plan.get("weights_sha256_before"), str) or len(plan["weights_sha256_before"]) != 64:
        raise ValueError("ablation plan weight digest invalid")
    if not isinstance(plan.get("mask_sha256_before"), str) or len(plan["mask_sha256_before"]) != 64:
        raise ValueError("ablation plan mask digest invalid")
    write_json_atomic(output_dir / "ablation_plan.json", plan)

    results = {}
    definitions = (
        ("baseline", []),
        ("frozen_learning", ["--freeze-learning-after-resume"]),
        ("single_ablation", [
            "--ablate-agent", str(plan["agent"]), "--ablate-layer", plan["layer"],
            "--ablate-row", str(plan["row"]), "--ablate-col", str(plan["col"]),
        ]),
    )
    for name, flags in definitions:
        arm_dir = output_dir / name
        arm_dir.mkdir()
        receipt_path = arm_dir / "receipt.json"
        command = base_command(binary, source_checkpoint, arm_dir, receipt_path) + flags
        status.update({"status": "running", "current_arm": name})
        write_json_atomic(status_path, status)
        log = run_command(command, timeout_seconds)
        (arm_dir / "runner.log").write_text(log, encoding="utf-8")
        result = validate_arm(name, receipt_path, arm_dir, source_receipt,
                              plan if name == "single_ablation" else None, binary_sha)
        results[name] = result
        status.update({"status": "arm_completed", "last_completed_arm": name})
        write_json_atomic(status_path, status)
        print("CONTROL_ARM_OK", name, result["checkpoint_sha256"], result["rolling_event_sha256"], flush=True)

    manifest = {
        "schema": "are-selfmodel-causal-controls-188m-v1",
        "classification": "three matched 188M checkpoint continuations; one-million-episode pilot",
        "source": {
            "workflow_run_id": SOURCE_RUN_ID,
            "artifact_id": SOURCE_ARTIFACT_ID,
            "episodes": SOURCE_EPISODES,
            "checkpoint_sha256": SOURCE_CHECKPOINT_SHA256,
            "observer_sha256": SOURCE_OBSERVER_SHA256,
            "historical_188m_checkpoint_match": "UNVERIFIED",
        },
        "configuration": {
            "seed": SEED, "arm": "adaptive_damage", "damage_interval": DAMAGE_INTERVAL,
            "max_rounds": MAX_ROUNDS, "target_episodes": TARGET_EPISODES,
            "episodes_per_arm": TARGET_EPISODES - SOURCE_EPISODES,
            "observer_every": OBSERVER_EVERY,
            "ablation_selection_rule": "largest absolute active weight across all agents; ties keep first in agent/layer/row/column traversal order",
        },
        "ablation_plan": plan,
        "binary_sha256": binary_sha,
        "source_manifest_classification": source_manifest["classification"],
        "results": results,
        "causal_conclusion": "NOT_ESTABLISHED: one matched pilot per arm; results are descriptive and require replication and predeclared statistical analysis",
        "subjective_experience_measured": False,
        "consciousness_inferred": False,
    }
    write_json_atomic(output_dir / "control_comparison_manifest.json", manifest)
    status.update({"status": "success", "manifest": "control_comparison_manifest.json"})
    write_json_atomic(status_path, status)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=3600)
    args = parser.parse_args()
    run_experiment(binary=args.binary, input_dir=args.input_dir, output_dir=args.output_dir,
                   timeout_seconds=args.timeout_seconds)


if __name__ == "__main__":
    main()
