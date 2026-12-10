from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
TOX_UI = (ROOT / "engine" / "chemistry" / "toxicology_workspace.py").read_text(encoding="utf-8")
CONFIG = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
REQUIREMENTS = (ROOT / "requirements.txt").read_text(encoding="utf-8")
PACKAGES = (ROOT / "packages.txt").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
VERSION = (ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()


class PublicDeploymentConfigurationTests(unittest.TestCase):
    def test_uploaded_document_cache_is_session_scoped(self):
        self.assertIn(
            '@st.cache_data(show_spinner=False, max_entries=2, ttl=1800, scope="session")',
            APP,
        )

    def test_cloud_config_does_not_force_localhost_binding(self):
        self.assertNotIn('address = "127.0.0.1"', CONFIG)
        self.assertIn("headless = true", CONFIG)

    def test_public_upload_limit_is_bounded(self):
        self.assertIn("maxUploadSize = 50", CONFIG)
        self.assertIn("maxMessageSize = 50", CONFIG)

    def test_linux_ocr_dependencies_are_declared(self):
        self.assertIn("tesseract-ocr", PACKAGES)
        self.assertIn("tesseract-ocr-eng", PACKAGES)

    def test_numpy_is_declared_as_a_direct_dependency(self):
        self.assertIn("numpy>=2.0,<3", REQUIREMENTS)

    def test_application_version_is_consistent(self):
        self.assertEqual(VERSION, "0.11.0")
        self.assertIn(f'APP_VERSION = "{VERSION}"', APP)
        self.assertIn(f"# MoleculeTrace {VERSION}", README)

    def test_plotly_is_declared_for_interactive_3d_visualization(self):
        self.assertIn("plotly>=6.0,<7", REQUIREMENTS)
        self.assertIn("Molecular Learning Lab", APP)
        self.assertIn("approved_for_learning_lab", APP)

    def test_readme_explains_anonymous_use_and_hosted_privacy(self):
        self.assertIn("does not require researcher accounts", README)
        self.assertIn("processed by the hosting server", README)

    def test_toxicology_qsar_workflows_are_exposed(self):
        self.assertIn("Toxicology AI", APP)
        self.assertIn("render_toxicology_workspace", APP)
        self.assertIn("train_toxicity_model", TOX_UI)
        self.assertIn("toxicity_evidence_from_segments", APP)
        self.assertIn("scikit-learn", REQUIREMENTS)
        self.assertIn("scipy>=", REQUIREMENTS)
        self.assertIn("compound_id,smiles,measurement,units", TOX_UI)
        self.assertNotIn("CCO,1.25,mg/L", TOX_UI)


if __name__ == "__main__":
    unittest.main()
