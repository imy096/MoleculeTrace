from pathlib import Path
import unittest

from PIL import Image
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"


class IllustratedVisualAssets096Tests(unittest.TestCase):
    def test_all_eight_navigation_illustrations_exist(self):
        names = {
            "workspace.png", "molecular_analysis.png", "document_intelligence.png",
            "toxicity_prediction.png", "model_evaluation.png", "datasets.png",
            "reports_export.png", "about_methods.png",
        }
        folder = ASSETS / "navigation_icons"
        self.assertTrue(folder.is_dir())
        self.assertTrue(names.issubset({p.name for p in folder.glob("*.png")}))

    def test_navigation_illustrations_have_transparent_background(self):
        for path in (ASSETS / "navigation_icons").glob("*.png"):
            with Image.open(path) as image:
                self.assertEqual(image.mode, "RGBA", path.name)
                self.assertEqual(image.size, (128, 128), path.name)

    def test_banner_dimensions_and_asset_exist(self):
        with Image.open(ASSETS / "watercolor_lab_banner.png") as image:
            self.assertEqual(image.size, (1850, 408))

    def test_aspirin_reference_smiles_is_valid_and_formula_is_correct(self):
        molecule = Chem.MolFromSmiles("CC(=O)Oc1ccccc1C(=O)O")
        self.assertIsNotNone(molecule)
        self.assertEqual(rdMolDescriptors.CalcMolFormula(molecule), "C9H8O4")

    def test_rdkit_comic_mode_aspirin_artwork_exists(self):
        artwork = ASSETS / "aspirin_structure_rdkit_comic.png"
        self.assertTrue(artwork.is_file())
        with Image.open(artwork) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertGreater(image.width, 200)
            self.assertGreater(image.height, 150)

    def test_streamlit_deploy_toolbar_is_hidden(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        self.assertIn("stDeployButton", source)
        self.assertIn('toolbarMode = "minimal"', config)

    def test_sidebar_uses_custom_illustrations_not_emoji_radio(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("mt-nav-icon", source)
        self.assertIn("NAV_ITEMS", source)
        self.assertNotIn("st.radio(", source)


if __name__ == "__main__":
    unittest.main()
