"""Pre-registered paired analysis for the 188M RNG-fork replication study."""
from __future__ import annotations

import itertools
import math
import statistics


T_CRITICAL_95_DF7 = 2.364624251


def exact_paired_sign_flip_p(differences: list[float]) -> float:
    if not differences:
        raise ValueError("at least one paired difference is required")
    observed = abs(statistics.mean(differences))
    extreme = 0
    total = 0
    for signs in itertools.product((-1.0, 1.0), repeat=len(differences)):
        statistic = abs(statistics.mean(d * sign for d, sign in zip(differences, signs)))
        total += 1
        if statistic >= observed - 1e-15:
            extreme += 1
    return extreme / total


def holm_adjust(p_values: list[float]) -> list[float]:
    if any(p < 0.0 or p > 1.0 for p in p_values):
        raise ValueError("p-values must be within [0, 1]")
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    count = len(p_values)
    for rank, index in enumerate(order):
        running = max(running, (count - rank) * p_values[index])
        adjusted[index] = min(1.0, running)
    return adjusted


def _summarize(differences: list[float]) -> dict:
    n = len(differences)
    if n != 8:
        raise ValueError(f"pre-registered analysis requires exactly eight replicates, got {n}")
    mean = statistics.mean(differences)
    sd = statistics.stdev(differences)
    half_width = T_CRITICAL_95_DF7 * sd / math.sqrt(n)
    return {
        "n": n,
        "paired_differences": differences,
        "mean_difference": mean,
        "median_difference": statistics.median(differences),
        "sample_sd": sd,
        "ci95_t": [mean - half_width, mean + half_width],
        "p_exact_two_sided": exact_paired_sign_flip_p(differences),
    }


def analyze_replicates(results: dict, source_summary: dict, episodes_per_arm: int) -> dict:
    if episodes_per_arm <= 0:
        raise ValueError("episodes per arm must be positive")
    source_wins = source_summary["wins"]
    rates = {}
    for seed, arms in sorted(results.items(), key=lambda item: int(item[0])):
        rates[seed] = {}
        for arm_name in ("baseline", "frozen_learning", "single_ablation"):
            wins = arms[arm_name]["wins"]
            incremental = wins[2] - source_wins[2]
            if incremental < 0 or incremental > episodes_per_arm:
                raise ValueError(f"invalid incremental Agent 2 wins for seed {seed}, arm {arm_name}")
            rates[seed][arm_name] = incremental / episodes_per_arm
    if len(rates) != 8:
        raise ValueError(f"expected eight complete replicates, got {len(rates)}")

    contrasts = {}
    for label, control in (
        ("baseline_minus_frozen_learning", "frozen_learning"),
        ("baseline_minus_single_ablation", "single_ablation"),
    ):
        differences = [
            rates[seed]["baseline"] - rates[seed][control]
            for seed in rates
        ]
        contrasts[label] = _summarize(differences)
    raw = [contrasts[k]["p_exact_two_sided"] for k in contrasts]
    adjusted = holm_adjust(raw)
    for key, p_adj in zip(contrasts, adjusted):
        contrasts[key]["p_holm_adjusted"] = p_adj

    return {
        "primary_outcome": "Agent 2 incremental win proportion over the one-million-episode continuation",
        "replicate_level_rates": rates,
        "contrasts": contrasts,
        "method": {
            "unit": "replicate seed, not episode",
            "interval": "two-sided 95% t interval across eight paired replicate differences (df=7)",
            "test": "exact two-sided paired sign-flip randomization test",
            "multiplicity": "Holm correction across the two pre-registered primary contrasts",
            "episodes_per_arm": episodes_per_arm,
        },
    }
