from pathlib import Path
import ast
import unittest

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
TOX_UI = (ROOT / "engine" / "chemistry" / "toxicology_workspace.py").read_text(encoding="utf-8")


class HeaderNavigation096Tests(unittest.TestCase):
    def test_sidebar_toggle_callback_exists(self):
        self.assertIn("def _toggle_sidebar()", APP)
        self.assertIn('st.session_state["mt_sidebar_open_v096"] = not bool(', APP)

    def test_sidebar_state_markers_exist(self):
        self.assertIn("mt-sidebar-open", APP)
        self.assertIn("mt-sidebar-closed", APP)
        self.assertIn("mt_sidebar_toggle_v096", APP)

    def test_menu_button_has_open_and_close_icons(self):
        self.assertIn(":material/left_panel_open:", APP)
        self.assertIn(":material/left_panel_close:", APP)

    def test_sidebar_visibility_responds_to_state_marker(self):
        self.assertIn(":has(.mt-sidebar-open)", APP)
        self.assertIn(":has(.mt-sidebar-closed)", APP)

    def test_two_safe_header_actions_are_present(self):
        self.assertIn("mt-topnav-analyze", APP)
        self.assertIn("mt-topnav-literature", APP)
        self.assertNotIn("mt-topnav-toxicity", APP)
        self.assertNotIn("mt-topnav-evaluate", APP)

    def test_header_actions_use_consistent_body_font(self):
        self.assertIn('font-family: "Aptos", "Segoe UI", sans-serif !important;', APP)
        self.assertIn("font-weight: 550 !important;", APP)
        self.assertIn("letter-spacing: 0 !important;", APP)

    def test_header_buttons_have_flat_surfaces_and_no_heavy_shadows(self):
        self.assertIn("border-radius: 6px !important;", APP)
        self.assertIn("box-shadow: none !important;", APP)
        self.assertNotIn("st-key-mt-topnav-analyze button::before", APP)
        self.assertNotIn("st-key-mt-topnav-analyze button::after", APP)
        self.assertNotIn("transform: translateY(-2px)", APP)

    def test_sidebar_routes_are_distinct_and_complete(self):
        module = ast.parse(APP)
        nav_assignment = next(
            node for node in module.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "NAV_ITEMS" for target in node.targets)
        )
        nav_items = ast.literal_eval(nav_assignment.value)
        labels = [item[0] for item in nav_items]
        destinations = [item[1] for item in nav_items]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(destinations), len(set(destinations)))
        self.assertEqual(set(labels), {"Workspace", "Molecular Analysis", "Molecular Learning Lab", "Toxicology AI", "Document Intelligence", "Reports & Export", "About & Methods"})

    def test_about_page_is_structured_and_avoids_semicolon_copy(self):
        self.assertIn("### The workbench", APP)
        self.assertIn("### A typical research session", APP)
        self.assertIn("### Known boundaries", APP)
        self.assertIn("deterministic, rule-based patterns", APP)
        self.assertIn("not marked as verified against the original source", APP)
        about_page = APP.split('elif active_view == "About & Methods":', 1)[1]
        self.assertNotIn(chr(59), about_page)

    def test_reports_page_is_separate_from_document_intelligence(self):
        self.assertIn('elif active_view == "Reports & Export":', APP)
        self.assertIn('moleculetrace_document_report_v096', APP)
        self.assertIn('elif active_view == "Document Intelligence":', APP)

    def test_toxicology_ai_workflow_is_imported_and_routed(self):
        self.assertIn("engine.chemistry.toxicity", APP)
        self.assertIn("render_toxicology_workspace", APP)
        self.assertIn("train_toxicity_model", TOX_UI)
        self.assertIn('elif active_view == "Toxicology AI":', APP)
        self.assertIn("Molecular Learning Lab", APP)

    def test_active_state_is_subtle(self):
        self.assertIn("background: #f8eadb !important;", APP)
        self.assertIn('type="primary" if active_nav in active_labels else "secondary"', APP)


if __name__ == "__main__":
    unittest.main()
