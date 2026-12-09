import unittest
from collections import Counter
from unittest.mock import patch

from scripts import document_ingestion_benchmark as benchmark


class DocumentIngestionBenchmarkTests(unittest.TestCase):
    def test_random_sample_is_twenty_unique_articles_with_stratified_allocation(self):
        sample = benchmark.choose_sample()
        ids = [article_id for article_id, _ in sample]
        self.assertEqual(len(sample), 20)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(
            Counter(article["stratum"] for _, article in sample),
            Counter(benchmark.STRATUM_ALLOCATION),
        )

    def test_sampling_is_reproducible_for_same_seed(self):
        with patch.object(benchmark, "SEED", 20261210):
            first = [article_id for article_id, _ in benchmark.choose_sample()]
            second = [article_id for article_id, _ in benchmark.choose_sample()]
        self.assertEqual(first, second)

    def test_sampling_changes_when_seed_changes(self):
        with patch.object(benchmark, "SEED", 20261210):
            first = [article_id for article_id, _ in benchmark.choose_sample()]
        with patch.object(benchmark, "SEED", 20261211):
            second = [article_id for article_id, _ in benchmark.choose_sample()]
        self.assertNotEqual(first, second)

    def test_loader_only_processing_checks_page_anchors_and_repeatability(self):
        article = {
            "stratum": "PLOS",
            "title": "Synthetic loader-only fixture",
            "doi": "10.0000/example",
            "url": "https://example.invalid/document.pdf",
        }
        pages = [
            {
                "page": 1,
                "location": "PDF page 1",
                "text": "Public environmental research document page one.",
                "extraction_mode": "native_text",
            },
            {
                "page": 2,
                "location": "PDF page 2",
                "text": "Public environmental research document page two.",
                "extraction_mode": "native_text",
            },
        ]
        with (
            patch.object(benchmark, "download_pdf", return_value=b"%PDF-test"),
            patch.object(benchmark, "load_document", side_effect=[pages, pages]),
        ):
            result = benchmark.process_article("fixture", article)
        self.assertEqual(result["status"], "passed")
        self.assertTrue(result["source_locations_valid"])
        self.assertTrue(result["repeatable"])
        self.assertEqual(result["page_count"], 2)
        self.assertEqual(result["page_text_coverage"], 1.0)

    def test_loader_only_processing_rejects_invalid_page_anchors(self):
        article = {
            "stratum": "PLOS",
            "title": "Synthetic invalid-anchor fixture",
            "doi": "10.0000/example",
            "url": "https://example.invalid/document.pdf",
        }
        pages = [{
            "page": 2,
            "location": "PDF page 2",
            "text": "Text exists but page one is missing.",
            "extraction_mode": "native_text",
        }]
        with (
            patch.object(benchmark, "download_pdf", return_value=b"%PDF-test"),
            patch.object(benchmark, "load_document", side_effect=[pages, pages]),
        ):
            result = benchmark.process_article("fixture", article)
        self.assertEqual(result["status"], "failed")
        self.assertIn("source-location", result["error"])

    def test_loader_only_processing_rejects_non_repeatable_output(self):
        article = {
            "stratum": "PLOS",
            "title": "Synthetic repeatability fixture",
            "doi": "10.0000/example",
            "url": "https://example.invalid/document.pdf",
        }
        first = [{
            "page": 1,
            "location": "PDF page 1",
            "text": "First extraction.",
            "extraction_mode": "native_text",
        }]
        second = [{
            "page": 1,
            "location": "PDF page 1",
            "text": "Different extraction.",
            "extraction_mode": "native_text",
        }]
        with (
            patch.object(benchmark, "download_pdf", return_value=b"%PDF-test"),
            patch.object(benchmark, "load_document", side_effect=[first, second]),
        ):
            result = benchmark.process_article("fixture", article)
        self.assertEqual(result["status"], "failed")
        self.assertIn("different page records", result["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
