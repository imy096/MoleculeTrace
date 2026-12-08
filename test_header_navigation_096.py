from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")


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

    def test_four_header_actions_are_present(self):
        for name in ("analyze", "toxicity", "literature", "evaluate"):
            self.assertIn(f"mt-topnav-{name}", APP)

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

    def test_active_state_is_subtle(self):
        self.assertIn("background: #f8eadb !important;", APP)
        self.assertIn('type="primary" if active_nav in active_labels else "secondary"', APP)


if __name__ == "__main__":
    unittest.main()
