import ast
import unittest
from pathlib import Path

from engine.extraction.procedure_extractor import (
    ENGINE_VERSION,
    FIELD_PATTERNS,
    extract_procedures,
)


def make_segments(body, later_sections=None):
    segments = [{
        "page": 7,
        "location": "PDF page 7",
        "text": (
            "2.7 Synthesis of compound 6\n"
            "A mixture of substrate (0.1 mmol) and reagent (0.2 mmol) "
            "in toluene was stirred at 80 °C for 5 h, then filtered "
            "and purified by column chromatography.\n"
            + body
        ),
    }]
    for page, text in (later_sections or []):
        segments.append({
            "page": page,
            "location": f"PDF page {page}",
            "text": text,
        })
    return segments


class MoleculeTraceV060AccuracyRegressionTests(unittest.TestCase):
    def test_engine_version_is_065(self):
        self.assertEqual(ENGINE_VERSION, "0.6.5")

    def test_application_version_is_010(self):
        app_path = Path(__file__).parent / "app.py"
        tree = ast.parse(app_path.read_text(encoding="utf-8"))
        version = next(
            node.value.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "APP_VERSION" for target in node.targets)
            and isinstance(node.value, ast.Constant)
        )
        expected_version = (Path(__file__).parent / "VERSION.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(version, expected_version)

    def test_unicode_minus_is_preserved_in_temperature_match(self):
        text = "The mixture was maintained at −30 °C."
        matches = [m.group(0) for m in FIELD_PATTERNS["temperature_or_heating"].finditer(text)]
        self.assertEqual(matches, ["−30 °C"])

    def test_molar_mass_is_not_extracted_as_reagent_quantity(self):
        text = "Use 0.25 g reagent. HRMS calculated for the product: 1312.70 g/mol."
        matches = [m.group(0) for m in FIELD_PATTERNS["quantities"].finditer(text)]
        self.assertEqual(matches, ["0.25 g"])

    def test_nmr_proton_assignment_is_not_extracted_as_duration(self):
        text = "The aromatic region contains a signal assigned to 5 H-3."
        matches = [m.group(0) for m in FIELD_PATTERNS["duration"].finditer(text)]
        self.assertEqual(matches, [])

    def test_reduced_pressure_is_pressure_not_atmosphere(self):
        text = "The reaction was conducted under reduced pressure."
        pressure = [m.group(0) for m in FIELD_PATTERNS["pressure"].finditer(text)]
        atmosphere = [m.group(0) for m in FIELD_PATTERNS["atmosphere"].finditer(text)]
        self.assertEqual(pressure, ["under reduced pressure"])
        self.assertEqual(atmosphere, [])

    def test_numbered_top_level_section_ends_procedure(self):
        results = extract_procedures(make_segments(
            "",
            [
                (8, "3. UV/Vis Spectroscopic Studies\nAbsorption spectra were recorded."),
                (9, "4. Computational methods\nDensity functional theory calculations were performed."),
                (10, "5. Mechanistic studies\nA mechanistic investigation was performed."),
            ],
        ))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source_pages"], [7])
        self.assertNotIn("UV/Vis Spectroscopic Studies", results[0]["procedure_text"])
        self.assertNotIn("Computational methods", results[0]["procedure_text"])
        self.assertNotIn("Mechanistic studies", results[0]["procedure_text"])

    def test_un_numbered_spectroscopy_heading_ends_procedure(self):
        results = extract_procedures(make_segments(
            "UV/Vis Spectroscopic Studies\nAbsorption spectra were recorded.",
        ))
        self.assertEqual(len(results), 1)
        self.assertNotIn("UV/Vis Spectroscopic Studies", results[0]["procedure_text"])

    def test_deeper_subsection_does_not_end_parent_procedure(self):
        results = extract_procedures(make_segments(
            "2.7.1 Additional experimental note\nThe crude material was washed and dried.",
            [(8, "3. UV/Vis Spectroscopic Studies\nAbsorption spectra were recorded.")],
        ))
        self.assertEqual(len(results), 1)
        self.assertIn("2.7.1 Additional experimental note", results[0]["procedure_text"])
        self.assertNotIn("UV/Vis Spectroscopic Studies", results[0]["procedure_text"])

    def test_legacy_solvent_alias_does_not_duplicate_evidence(self):
        results = extract_procedures([{
            "page": 4,
            "location": "PDF page 4",
            "text": (
                "3.2 General procedure A\n"
                "To a solution of starting material (1.0 mmol) in ethanol "
                "was added reagent (1.2 mmol). The mixture was stirred at "
                "25 °C for 2 hours under nitrogen and purified by "
                "column chromatography to afford the product in 72% yield."
            ),
        }])
        self.assertEqual(len(results), 1)
        evidence = results[0]["evidence"]
        ethanol_rows = [e for e in evidence if e["matched_text"].lower() == "ethanol"]
        self.assertEqual(len(ethanol_rows), 1)
        self.assertEqual(ethanol_rows[0]["field"], "solvent_mentions")
        status = {f["field"]: f["status"] for f in results[0]["field_status"]}
        self.assertEqual(status["solvent_or_reagent_mentions"], "detected")


if __name__ == "__main__":
    unittest.main(verbosity=2)
