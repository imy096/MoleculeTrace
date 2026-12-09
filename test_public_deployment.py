from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
CONFIG = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
REQUIREMENTS = (ROOT / "requirements.txt").read_text(encoding="utf-8")
PACKAGES = (ROOT / "packages.txt").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")

class PublicDocumentWorkbenchConfigurationTests(unittest.TestCase):
    def test_document_cache_is_session_scoped(self):
        self.assertIn('scope="session"', APP)
    def test_cloud_configuration_does_not_force_localhost(self):
        self.assertNotIn('address = "127.0.0.1"', CONFIG)
        self.assertIn("headless = true", CONFIG)
    def test_upload_size_is_bounded(self):
        self.assertIn("maxUploadSize = 50", CONFIG)
        self.assertIn("maxMessageSize = 50", CONFIG)
    def test_xsrf_and_cors_are_enabled(self):
        self.assertIn("enableCORS = true", CONFIG)
        self.assertIn("enableXsrfProtection = true", CONFIG)
    def test_ocr_system_packages_are_declared(self):
        self.assertIn("tesseract-ocr", PACKAGES)
        self.assertIn("tesseract-ocr-eng", PACKAGES)
    def test_runtime_manifest_excludes_retired_chemistry_packages(self):
        self.assertNotIn("rdkit", REQUIREMENTS.casefold())
        self.assertNotIn("scikit-learn", REQUIREMENTS.casefold())
    def test_readme_explains_privacy(self):
        lowered = README.casefold()
        self.assertIn("researchers do not need to create accounts", lowered)
        self.assertIn("processed on the hosting server", lowered)
        self.assertIn("do not upload confidential", lowered)
    def test_app_has_no_retired_chemical_workflows(self):
        for token in ("engine.chemistry", "extract_procedures", "toxicity prediction", "smiles"):
            self.assertNotIn(token.casefold(), APP.casefold())

if __name__ == "__main__":
    unittest.main()
