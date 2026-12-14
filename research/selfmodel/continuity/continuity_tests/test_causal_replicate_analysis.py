import unittest

from causal_replicate_analysis import analyze_replicates, exact_paired_sign_flip_p, holm_adjust
from run_causal_controls_188m_replicated import REPLICATE_SEEDS


class ReplicateAnalysisTests(unittest.TestCase):
    def test_replicated_runner_import_and_seed_manifest(self):
        self.assertEqual(REPLICATE_SEEDS, (
            395260311, 1308681587, 1469547459, 310440289,
            3785977671, 163121215, 1024637813, 708683278,
        ))

    def test_exact_sign_flip_extreme_and_null(self):
        self.assertAlmostEqual(exact_paired_sign_flip_p([1.0] * 8), 2 / 256)
        self.assertEqual(exact_paired_sign_flip_p([0.0] * 8), 1.0)

    def test_holm_adjustment(self):
        self.assertEqual(holm_adjust([0.01, 0.04]), [0.02, 0.04])

    def test_analysis_uses_incremental_wins_and_replicates(self):
        source = {"wins": [10, 20, 30]}
        results = {}
        for seed in (101, 202, 303, 404, 505, 606, 707, 808):
            arms = {}
            for name, extra in (("baseline", 60), ("frozen_learning", 50), ("single_ablation", 40)):
                arms[name] = {"wins": [10, 20, 30 + extra]}
            results[str(seed)] = arms
        analysis = analyze_replicates(results, source, 100)
        self.assertEqual(analysis["replicate_level_rates"]["101"]["baseline"], 0.6)
        self.assertAlmostEqual(analysis["contrasts"]["baseline_minus_frozen_learning"]["mean_difference"], 0.1)
        self.assertAlmostEqual(analysis["contrasts"]["baseline_minus_single_ablation"]["mean_difference"], 0.2)

    def test_rejects_missing_replicate(self):
        with self.assertRaises(ValueError):
            analyze_replicates({}, {"wins": [0, 0, 0]}, 100)


if __name__ == "__main__":
    unittest.main()
