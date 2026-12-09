from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parent


class MoleculeTraceStreamlitSmokeTests(unittest.TestCase):
    def test_all_eight_sidebar_workspaces_render(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        self.assertEqual(len(app.exception), 0, "Initial Workspace render raised an exception.")

        routes = [
            ("Workspace", "mt_sidebar_nav_v095_workspace", "A practical workbench for molecular research"),
            ("Molecular Analysis", "mt_sidebar_nav_v095_molecular_analysis", "Analyze a molecule"),
            ("Document Intelligence", "mt_sidebar_nav_v095_document_intelligence", "Scientific document intelligence"),
            ("Toxicity Prediction", "mt_sidebar_nav_v095_toxicity_prediction", "Screen compounds with a trained endpoint model"),
            ("Model Evaluation", "mt_sidebar_nav_v095_model_evaluation", "Assess model performance"),
            ("Datasets", "mt_sidebar_nav_v095_datasets", "Prepare a labelled research dataset"),
            ("Reports & Export", "mt_sidebar_nav_v095_reports_export", "Reports and export centre"),
            ("About & Methods", "mt_sidebar_nav_v095_about_methods", "About MoleculeTrace"),
        ]

        for destination, button_key, expected_heading in routes:
            with self.subTest(destination=destination):
                button = next(
                    (item for item in app.button if item.key == button_key),
                    None,
                )
                self.assertIsNotNone(button, f"Sidebar button not found: {button_key}")
                button.click().run()
                self.assertEqual(
                    app.session_state["mt_active_nav_v096"],
                    destination,
                    f"Sidebar did not navigate to {destination}.",
                )
                self.assertEqual(
                    len(app.exception),
                    0,
                    f"The {destination} workspace raised a Streamlit exception.",
                )
                self.assertIn(
                    expected_heading,
                    [element.value for element in app.subheader],
                    f"The {destination} button did not render its own workspace content.",
                )

    def test_reports_page_builds_document_exports_from_current_session_data(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45)
        app.session_state["mt_active_nav_v096"] = "Reports & Export"
        app.session_state["moleculetrace_document_report_v096"] = {
            "file_name": "quality_check_fixture.pdf",
            "document_summary": {
                "characters_extracted": 42,
                "segments": 1,
                "pdf_pages": 1,
                "ocr_segments": 0,
                "two_column_pages": 0,
                "reading_order_methods": {"native_coordinate_order": 1},
                "extraction_modes": {"native_text": 1},
                "ingestion_warnings": [],
            },
            "candidate_procedures": [],
            "full_text": "[PDF page 1]\\nSynthetic report integration fixture.",
            "export_result": {
                "export_type": "moleculetrace_session",
                "file_name": "quality_check_fixture.pdf",
                "segments": [{"page": 1, "text": "Synthetic report integration fixture."}],
                "candidate_procedures": [],
            },
        }
        app.run()
        self.assertEqual(
            len(app.exception),
            0,
            "Reports & Export failed while generating document PDF/CSV/JSON downloads.",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
