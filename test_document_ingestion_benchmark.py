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

    def test_pdf_url_requires_an_exact_trusted_https_hostname(self):
        parsed, hostname = benchmark._validate_pdf_url("https://link.springer.com/content/example.pdf")
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(hostname, "link.springer.com")
        for trusted in ("https://idp.springer.com/login", "https://idp.nature.com/login", "https://mdpi-res.com/files/example.pdf"):
            self.assertIn(benchmark._validate_pdf_url(trusted)[1], benchmark.TRUSTED_PDF_HOSTS)
        for rejected in (
            "http://link.springer.com/example.pdf",
            "https://link.springer.com.evil.example/example.pdf",
            "https://evil-link.springer.com/example.pdf",
            "https://user:pass@link.springer.com/example.pdf",
            "https://link.springer.com:8443/example.pdf",
            "https://link.springer.com/example.pdf#fragment",
        ):
            with self.subTest(url=rejected):
                with self.assertRaises(ValueError):
                    benchmark._validate_pdf_url(rejected)

    def test_pdf_redirect_handler_rejects_untrusted_destination(self):
        from urllib.request import Request

        handler = benchmark._TrustedRedirectHandler()
        request = Request("https://link.springer.com/source.pdf")
        with self.assertRaisesRegex(ValueError, "trusted HTTPS publisher allowlist"):
            handler.redirect_request(request, None, 302, "Found", {}, "https://attacker.example/redirected.pdf")

    def test_referer_is_only_returned_for_validated_hosts(self):
        self.assertEqual(benchmark._referer_for_url("https://link.springer.com/paper.pdf"), "https://link.springer.com/")
        self.assertIsNone(benchmark._referer_for_url("https://link.springer.com.attacker.example/paper.pdf"))



if __name__ == "__main__":
    unittest.main(verbosity=2)
