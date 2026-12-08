import unittest
from collections import Counter

from scripts import article_benchmark, article_stress_benchmark


class RandomizedBenchmarkSamplingTests(unittest.TestCase):
    def _assert_sampling_contract(self, module):
        original_seed = module.SEED
        try:
            module.SEED = 20261209
            first = module.choose_sample()
            repeated = module.choose_sample()
            module.SEED = 20261210
            second_seed = module.choose_sample()

            first_ids = [article_id for article_id, _ in first]
            repeated_ids = [article_id for article_id, _ in repeated]
            second_ids = [article_id for article_id, _ in second_seed]

            self.assertEqual(first_ids, repeated_ids)
            self.assertNotEqual(first_ids, second_ids)
            self.assertEqual(len(first_ids), sum(module.STRATUM_ALLOCATION.values()))
            self.assertEqual(len(first_ids), len(set(first_ids)))
            self.assertEqual(
                Counter(article["stratum"] for _, article in first),
                Counter(module.STRATUM_ALLOCATION),
            )
        finally:
            module.SEED = original_seed

    def test_negative_control_article_sample_is_seeded_and_stratified(self):
        self._assert_sampling_contract(article_benchmark)

    def test_document_stress_sample_is_seeded_and_stratified(self):
        self._assert_sampling_contract(article_stress_benchmark)


if __name__ == "__main__":
    unittest.main(verbosity=2)
