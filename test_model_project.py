import hashlib
import io
import json
import unittest
import zipfile

from engine.chemistry.model_project import (
    PROJECT_FORMAT,
    create_model_project,
    read_model_project,
)
from engine.chemistry.toxicity import prepare_binary_dataset, prepared_dataset_csv


ROWS = [
    {"smiles": "CCO", "endpoint": "active"},
    {"smiles": "CCCO", "endpoint": "active"},
    {"smiles": "CCCCO", "endpoint": "active"},
    {"smiles": "CC(C)O", "endpoint": "active"},
    {"smiles": "CCN", "endpoint": "active"},
    {"smiles": "CCCN", "endpoint": "active"},
    {"smiles": "c1ccccc1", "endpoint": "inactive"},
    {"smiles": "Cc1ccccc1", "endpoint": "inactive"},
    {"smiles": "Oc1ccccc1", "endpoint": "inactive"},
    {"smiles": "Nc1ccccc1", "endpoint": "inactive"},
    {"smiles": "Clc1ccccc1", "endpoint": "inactive"},
    {"smiles": "c1ccncc1", "endpoint": "inactive"},
]


def make_prepared():
    return prepare_binary_dataset(ROWS, "smiles", "endpoint", "active", "inactive")


def make_bundle():
    return {
        "endpoint_name": "Unit-test endpoint",
        "endpoint_definition": "Synthetic software-test labels only.",
        "data_source": "Unit-test fixture; not experimental evidence.",
        "split_strategy": "similarity_cluster",
        "requested_model_type": "Auto (compare & tune all)",
        "model_type": "Random Forest",
        "test_size_requested": 0.25,
        "calibration_size_requested": 0.15,
        "conformal_alpha": 0.10,
        "random_state": 42,
        "positive_label": "active",
        "negative_label": "inactive",
        "smiles_column": "smiles",
        "label_column": "endpoint",
        "study_column": None,
    }


class ModelProjectTests(unittest.TestCase):
    def test_project_round_trip_preserves_dataset_and_training_settings(self):
        prepared = make_prepared()
        archive_bytes = create_model_project(
            prepared, make_bundle(), app_version="0.9.10"
        )
        restored = read_model_project(archive_bytes)

        self.assertEqual(restored["metadata"]["format"], PROJECT_FORMAT)
        self.assertEqual(restored["metadata"]["application_version"], "0.9.10")
        self.assertEqual(
            restored["metadata"]["dataset_sha256"],
            hashlib.sha256(prepared_dataset_csv(prepared)).hexdigest(),
        )
        self.assertEqual(
            len(restored["prepared_dataset"]["records"]),
            len(prepared["records"]),
        )
        self.assertEqual(
            restored["prepared_dataset"]["positive_label"], "active"
        )
        self.assertEqual(
            restored["prepared_dataset"]["negative_label"], "inactive"
        )
        self.assertEqual(
            restored["training_config"]["model_type"],
            "Auto (compare & tune all)",
        )
        self.assertEqual(restored["training_config"]["random_state"], 42)
        self.assertEqual(restored["training_config"]["split_strategy"], "similarity_cluster")
        self.assertEqual(restored["prepared_dataset"]["smiles_column"], "smiles")
        self.assertEqual(restored["prepared_dataset"]["label_column"], "endpoint")
        self.assertEqual(
            restored["prepared_dataset"]["records"][0]["original_smiles"],
            ROWS[0]["smiles"],
        )
        self.assertEqual(
            restored["prepared_dataset"]["counts"]["valid_unique_compounds"],
            len(prepared["records"]),
        )
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            self.assertEqual(
                sorted(archive.namelist()), ["dataset.csv", "project.json"]
            )
            self.assertEqual(json.loads(archive.read("project.json"))["restore_mode"], "retrain_from_curated_dataset")


    def test_study_level_project_round_trip_preserves_study_ids(self):
        rows = [
            {"smiles": row["smiles"], "endpoint": row["endpoint"], "study_id": f"PUB-{index // 3}"}
            for index, row in enumerate(ROWS)
        ]
        prepared = prepare_binary_dataset(
            rows, "smiles", "endpoint", "active", "inactive", study_column="study_id"
        )
        bundle = make_bundle()
        bundle["split_strategy"] = "study"
        bundle["study_column"] = "study_id"
        archive_bytes = create_model_project(prepared, bundle, app_version="0.9.11")
        restored = read_model_project(archive_bytes)
        self.assertEqual(restored["prepared_dataset"]["study_column"], "study_id")
        self.assertEqual(restored["training_config"]["split_strategy"], "study")
        self.assertEqual(
            [record["study_ids"] for record in restored["prepared_dataset"]["records"]],
            [record["study_ids"] for record in prepared["records"]],
        )
        self.assertEqual(restored["training_config"]["random_state"], 42)

    def test_modified_dataset_is_rejected_by_checksum(self):
        original = create_model_project(
            make_prepared(), make_bundle(), app_version="0.9.8"
        )
        tampered = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(original), "r") as source:
            with zipfile.ZipFile(tampered, "w", zipfile.ZIP_DEFLATED) as target:
                target.writestr("project.json", source.read("project.json"))
                target.writestr("dataset.csv", source.read("dataset.csv") + b"\n")
        with self.assertRaisesRegex(ValueError, "checksum"):
            read_model_project(tampered.getvalue())

    def test_unexpected_archive_members_are_rejected(self):
        data = create_model_project(
            make_prepared(), make_bundle(), app_version="0.9.8"
        )
        output = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data), "r") as source:
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
                for name in source.namelist():
                    target.writestr(name, source.read(name))
                target.writestr("../unexpected.txt", "not allowed")
        with self.assertRaisesRegex(ValueError, "only project.json and dataset.csv"):
            read_model_project(output.getvalue())

    def test_invalid_model_type_is_rejected(self):
        data = create_model_project(
            make_prepared(), make_bundle(), app_version="0.9.8"
        )
        output = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data), "r") as source:
            metadata = json.loads(source.read("project.json"))
            metadata["training"]["model_type"] = "Unknown model"
            dataset = source.read("dataset.csv")
        output_bytes = io.BytesIO()
        with zipfile.ZipFile(output_bytes, "w", zipfile.ZIP_DEFLATED) as target:
            target.writestr("project.json", json.dumps(metadata))
            target.writestr("dataset.csv", dataset)
        with self.assertRaisesRegex(ValueError, "unsupported model selection"):
            read_model_project(output_bytes.getvalue())


if __name__ == "__main__":
    unittest.main()
