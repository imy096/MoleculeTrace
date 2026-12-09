import unittest
from collections import Counter

from scripts import article_benchmark, article_stress_benchmark, document_ingestion_benchmark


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



class PublisherRefererValidationTests(unittest.TestCase):
    def test_article_benchmark_referer_requires_exact_https_host(self):
        self.assertEqual(
            article_benchmark._referer_for_url("https://link.springer.com/article/example"),
            "https://link.springer.com/",
        )
        self.assertIsNone(
            article_benchmark._referer_for_url("https://evil.example/link.springer.com/article"),
        )
        self.assertIsNone(
            article_benchmark._referer_for_url("https://link.springer.com.evil.example/article"),
        )
        self.assertIsNone(
            article_benchmark._referer_for_url("http://link.springer.com/article"),
        )
        self.assertIsNone(
            article_benchmark._referer_for_url("https://user@link.springer.com.evil.example/article"),
        )

    def test_document_benchmark_referer_requires_exact_https_host(self):
        self.assertEqual(
            document_ingestion_benchmark._referer_for_url("https://www.frontiersin.org/article/example"),
            "https://www.frontiersin.org/",
        )
        self.assertEqual(
            document_ingestion_benchmark._referer_for_url(
                "https://public-pages-files-2025.frontiersin.org/example.pdf"
            ),
            "https://www.frontiersin.org/",
        )
        self.assertIsNone(
            document_ingestion_benchmark._referer_for_url("https://evil.example/frontiersin.org/article"),
        )
        self.assertIsNone(
            document_ingestion_benchmark._referer_for_url("https://www.frontiersin.org.evil.example/article"),
        )
        self.assertIsNone(
            document_ingestion_benchmark._referer_for_url("http://www.frontiersin.org/article"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
