from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent
APP_SOURCE = (ROOT / "app.py").read_text(encoding="utf-8")

class MoleculeTraceDocumentWorkbenchTests(unittest.TestCase):
    def test_four_workspaces_render_without_exceptions(self):
        for page in ("Workspace", "Document Intelligence", "Reports & Export", "About & Methods"):
            with self.subTest(page=page):
                app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45)
                app.session_state["mt_navigation_v100"] = page
                app.run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(app.session_state["mt_navigation_v100"], page)

    def test_retired_chemistry_features_are_not_loaded_by_the_app(self):
        for token in ("engine.chemistry", "extract_procedures", "procedure_extractor", "train_toxicity_model", "Toxicity Prediction", "SMILES", "RDKit"):
            self.assertNotIn(token.casefold(), APP_SOURCE.casefold())

    def test_two_app_sessions_have_independent_document_state(self):
        first = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        second = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        first.session_state["mt_document_record_v100"] = {
            "file_name": "private-session-one.txt",
            "source_sha256": "a" * 64,
            "summary": {"segments": 1},
        }
        first.run()
        second.run()
        self.assertIn("mt_document_record_v100", first.session_state)
        self.assertNotIn("mt_document_record_v100", second.session_state)

    def test_document_page_has_upload_control(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45)
        app.session_state["mt_navigation_v100"] = "Document Intelligence"
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any(item.label == "Choose a document" for item in app.file_uploader))

if __name__ == "__main__":
    unittest.main(verbosity=2)
