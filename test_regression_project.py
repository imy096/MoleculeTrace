import hashlib
import io
import json
import math
import unittest
import zipfile

from engine.chemistry.regression_project import (
    PROJECT_FORMAT,
    create_regression_project,
    read_regression_project,
)
from engine.chemistry.toxicity_regression import prepare_regression_dataset, regression_dataset_csv

SMILES = [
    "CCO", "CCCO", "CCCCO", "CC(C)O", "CCN", "CCCN", "CCCCN",
    "CC(=O)O", "CCC(=O)O", "CCCC(=O)O", "c1ccccc1", "Cc1ccccc1",
    "Oc1ccccc1", "Nc1ccccc1", "Clc1ccccc1", "Brc1ccccc1", "CC(=O)N",
    "CCC(=O)N", "CCOC", "CCCOC", "CCS", "CCCS", "CC#N", "CCC#N",
    "C1CCCCC1", "C1CCCC1", "C1CCOCC1", "c1ccncc1", "c1ccoc1",
    "c1ccsc1", "CC(=O)OCC", "CC(C)C", "CC(C)CC", "CCCCCC",
]


def make_prepared():
    rows = [
        {"smiles": smiles, "measurement": str(0.5 + index * 0.2)}
        for index, smiles in enumerate(SMILES)
    ]
    return prepare_regression_dataset(rows, "smiles", "measurement", target_transform="log10")


def make_bundle():
    return {
        "endpoint_name": "Unit-test continuous endpoint",
        "endpoint_definition": "Synthetic software-test values only.",
        "units": "test units",
        "data_source": "Unit-test fixture; not experimental evidence.",
        "split_strategy": "similarity_cluster",
        "requested_model_type": "Elastic Net",
        "model_type": "Elastic Net",
        "target_transform": "log10",
        "test_size_requested": 0.2,
        "calibration_size_requested": 0.15,
        "conformal_alpha": 0.1,
        "random_state": 42,
        "smiles_column": "smiles",
        "value_column": "measurement",
    }


class RegressionProjectTests(unittest.TestCase):
    def test_project_round_trip_preserves_measurements_and_settings(self):
        prepared = make_prepared()
        archive = create_regression_project(prepared, make_bundle(), app_version="0.9.10")
        restored = read_regression_project(archive)
        self.assertEqual(restored["metadata"]["format"], PROJECT_FORMAT)
        self.assertEqual(restored["metadata"]["application_version"], "0.9.10")
        self.assertEqual(
            restored["metadata"]["dataset_sha256"],
            hashlib.sha256(regression_dataset_csv(prepared)).hexdigest(),
        )
        self.assertEqual(len(restored["prepared_dataset"]["records"]), len(prepared["records"]))
        self.assertEqual(restored["training_config"]["model_type"], "Elastic Net")
        self.assertEqual(restored["training_config"]["split_strategy"], "similarity_cluster")
        self.assertEqual(restored["training_config"]["units"], "test units")
        self.assertEqual(restored["prepared_dataset"]["smiles_column"], "smiles")
        self.assertEqual(restored["prepared_dataset"]["value_column"], "measurement")
        self.assertAlmostEqual(
            restored["prepared_dataset"]["records"][0]["target"],
            math.log10(restored["prepared_dataset"]["records"][0]["raw_target"]),
            places=12,
        )
        self.assertEqual(
            restored["prepared_dataset"]["records"][0]["original_smiles"],
            SMILES[0],
        )
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            self.assertEqual(sorted(zf.namelist()), ["dataset.csv", "project.json"])
            self.assertEqual(
                json.loads(zf.read("project.json"))["restore_mode"],
                "retrain_from_curated_measurements",
            )

    def test_tampered_dataset_is_rejected(self):
        original = create_regression_project(make_prepared(), make_bundle(), app_version="0.9.10")
        tampered = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(original), "r") as source:
            with zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as target:
                target.writestr("project.json", source.read("project.json"))
                target.writestr("dataset.csv", source.read("dataset.csv") + b"\n")
        with self.assertRaisesRegex(ValueError, "checksum"):
            read_regression_project(tampered.getvalue())

    def test_unexpected_archive_member_is_rejected(self):
        original = create_regression_project(make_prepared(), make_bundle(), app_version="0.9.10")
        output = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(original), "r") as source:
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
                for name in source.namelist():
                    target.writestr(name, source.read(name))
                target.writestr("../unexpected.txt", "no")
        with self.assertRaisesRegex(ValueError, "only project.json and dataset.csv"):
            read_regression_project(output.getvalue())


if __name__ == "__main__":
    unittest.main()
