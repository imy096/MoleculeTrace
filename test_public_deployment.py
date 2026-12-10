from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
CONFIG = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
REQUIREMENTS = (ROOT / "requirements.txt").read_text(encoding="utf-8")
PACKAGES = (ROOT / "packages.txt").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
VERSION = (ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()
INSTALLER = (ROOT / "INSTALL_MOLECULETRACE.ps1").read_text(encoding="utf-8")
RUNNER = (ROOT / "RUN_MOLECULETRACE.cmd").read_text(encoding="utf-8")
DIAGNOSTICS = (ROOT / "diagnostics.py").read_text(encoding="utf-8")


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
        self.assertIn("tesseract-ocr-ara", PACKAGES)

    def test_numpy_is_declared_as_a_direct_dependency(self):
        self.assertIn("numpy>=2.0,<3", REQUIREMENTS)

    def test_application_version_is_consistent(self):
        self.assertRegex(VERSION, r"^\d+\.\d+\.\d+$")
        version_loader = 'APP_VERSION = (Path(__file__).resolve().parent / "VERSION.txt")'
        self.assertIn(version_loader, APP)
        self.assertIn(version_loader, DIAGNOSTICS)
        self.assertIn(f"# MoleculeTrace {VERSION}", README)

    def test_windows_installer_checks_direct_python_before_launcher(self):
        self.assertIn("function Invoke-PythonRuntimeProbe", INSTALLER)
        self.assertIn('$ErrorActionPreference = "Continue"', INSTALLER)
        self.assertLess(INSTALLER.index("$Candidates = @()"), INSTALLER.index("$PyLauncher = Get-Command"))

    def test_windows_launcher_reads_the_release_version(self):
        self.assertIn("set /p APP_VERSION=<VERSION.txt", RUNNER)
        self.assertIn("Starting MoleculeTrace %APP_VERSION%", RUNNER)

    def test_plotly_is_declared_for_interactive_3d_visualization(self):
        self.assertIn("plotly>=6.0,<7", REQUIREMENTS)
        self.assertIn("Molecular Learning Lab", APP)
        self.assertIn("approved_for_learning_lab", APP)
        self.assertNotIn("use_container_width=True", APP)
        self.assertIn('width="stretch"', APP)

    def test_readme_explains_anonymous_use_and_hosted_privacy(self):
        self.assertIn("does not require researcher accounts", README)
        self.assertIn("processed by the hosting server", README)

    def test_prediction_workflows_are_not_exposed_by_the_application(self):
        self.assertNotIn("Toxicity Prediction", APP)
        self.assertNotIn("Model Evaluation", APP)
        self.assertNotIn("train_toxicity_model", APP)


if __name__ == "__main__":
    unittest.main()
