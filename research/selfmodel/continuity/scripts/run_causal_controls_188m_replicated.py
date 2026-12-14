#!/usr/bin/env python3
"""Run eight pre-registered matched RNG-fork replications from the immutable 188M checkpoint."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from run_causal_controls_188m import (
    DAMAGE_INTERVAL, MAX_ROUNDS, OBSERVER_EVERY, SEED, SOURCE_EPISODES,
    SOURCE_CHECKPOINT_SHA256, TARGET_EPISODES, base_command, read_json,
    run_command, sha256_file, validate_arm, validate_source, write_json_atomic,
)
from causal_replicate_analysis import analyze_replicates

REPLICATE_SEEDS = (395260311, 1308681587, 1469547459, 310440289, 3785977671, 163121215, 1024637813, 708683278)


def run_replicated(*, binary: Path, input_dir: Path, output_dir: Path,
                   timeout_seconds: int = 3600) -> dict:
    if output_dir.exists():
        raise ValueError(f"refusing to overwrite existing output directory: {output_dir}")
    source_manifest, source_receipt = validate_source(input_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    source_dir = output_dir / "input_188m"
    shutil.copytree(input_dir, source_dir)
    source_checkpoint = source_dir / "current_state.bin"
    binary_sha = sha256_file(binary)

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
    if (plan.get("agent"), plan.get("layer"), plan.get("row"), plan.get("col")) != (2, "w1", 0, 7):
        raise ValueError("pre-registered ablation target no longer matches the 188M source")
    if len(plan.get("weights_sha256_before", "")) != 64 or len(plan.get("mask_sha256_before", "")) != 64:
        raise ValueError("ablation plan hashes invalid")
    write_json_atomic(output_dir / "ablation_plan.json", plan)

    all_results = {}
    fork_hashes = {}
    definitions = (
        ("baseline", []),
        ("frozen_learning", ["--freeze-learning-after-resume"]),
        ("single_ablation", [
            "--ablate-agent", str(plan["agent"]), "--ablate-layer", plan["layer"],
            "--ablate-row", str(plan["row"]), "--ablate-col", str(plan["col"]),
        ]),
    )
    for replicate_seed in REPLICATE_SEEDS:
        replicate_dir = output_dir / f"replicate_{replicate_seed}"
        replicate_dir.mkdir()
        replicate_results = {}
        for name, flags in definitions:
            arm_dir = replicate_dir / name
            arm_dir.mkdir()
            receipt_path = arm_dir / "receipt.json"
            command = base_command(binary, source_checkpoint, arm_dir, receipt_path, replicate_seed) + flags
            log = run_command(command, timeout_seconds)
            (arm_dir / "runner.log").write_text(log, encoding="utf-8")
            result = validate_arm(
                name, receipt_path, arm_dir, source_receipt,
                plan if name == "single_ablation" else None, binary_sha,
                expected_replicate_seed=replicate_seed,
            )
            replicate_results[name] = result
            print("REPLICATE_ARM_OK", replicate_seed, name, result["checkpoint_sha256"], result["continuation_rng_sha256"], flush=True)
        hashes = {v["continuation_rng_sha256"] for v in replicate_results.values()}
        if len(hashes) != 1:
            raise ValueError(f"matched arms received different RNG streams for replicate {replicate_seed}")
        fork_hash = next(iter(hashes))
        if fork_hash in fork_hashes.values():
            raise ValueError("different replicate seeds produced duplicate RNG stream digests")
        fork_hashes[str(replicate_seed)] = fork_hash
        all_results[str(replicate_seed)] = replicate_results
        write_json_atomic(output_dir / "replication_progress.json", {
            "completed_replicates": list(all_results),
            "rng_fork_sha256": fork_hashes,
            "status": "running",
        })

    analysis = analyze_replicates(all_results, source_receipt["summary"], TARGET_EPISODES - SOURCE_EPISODES)
    write_json_atomic(output_dir / "statistical_analysis.json", analysis)
    manifest = {
        "schema": "are-selfmodel-causal-controls-188m-replicated-v1",
        "classification": "eight pre-registered post-checkpoint RNG-fork replications; 24 matched one-million-episode arm continuations",
        "source": {
            "workflow_run_id": 49349852405,
            "artifact_id": 16792326087,
            "episodes": SOURCE_EPISODES,
            "checkpoint_sha256": SOURCE_CHECKPOINT_SHA256,
            "historical_188m_checkpoint_match": "UNVERIFIED",
            "source_manifest_classification": source_manifest["classification"],
        },
        "replicate_seeds": list(REPLICATE_SEEDS),
        "replicate_seed_generation": "Python 3.12 random.Random(20261214).sample(range(1, 2**32), 8), generated before outcomes were observed",
        "configuration": {
            "checkpoint_seed": SEED, "arm": "adaptive_damage",
            "damage_interval": DAMAGE_INTERVAL, "max_rounds": MAX_ROUNDS,
            "target_episodes": TARGET_EPISODES, "episodes_per_arm": TARGET_EPISODES - SOURCE_EPISODES,
            "observer_every": OBSERVER_EVERY,
            "rng_fork_rule": "after verified checkpoint load, reseed three policy RNGs and three lesion RNGs from replicate seed; no learned/model/memory/counter state is changed",
        },
        "ablation_plan": plan,
        "binary_sha256": binary_sha,
        "rng_fork_sha256": fork_hashes,
        "results": all_results,
        "statistical_analysis": analysis,
        "causal_conclusion": "NOT_ESTABLISHED until independent artifact audits and the pre-registered analysis are reviewed",
        "subjective_experience_measured": False,
        "consciousness_inferred": False,
    }
    write_json_atomic(output_dir / "replicated_control_manifest.json", manifest)
    write_json_atomic(output_dir / "replication_progress.json", {
        "completed_replicates": list(all_results), "rng_fork_sha256": fork_hashes, "status": "success",
    })
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=3600)
    args = parser.parse_args()
    run_replicated(binary=args.binary, input_dir=args.input_dir, output_dir=args.output_dir,
                   timeout_seconds=args.timeout_seconds)


if __name__ == "__main__":
    main()
