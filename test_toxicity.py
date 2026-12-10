import unittest
import fitz
import numpy as np

from engine.chemistry.toxicity import (
    alert_template_csv,
    csv_headers,
    dataset_template_csv,
    evaluate_external_dataset,
    external_validation_csv,
    evaluate_smarts_alerts,
    parse_alert_csv,
    parse_csv_bytes,
    predict_batch,
    predict_smiles,
    prepare_binary_dataset,
    prepared_dataset_csv,
    toxicity_evidence_csv,
    toxicity_evidence_from_segments,
    train_toxicity_model,
    _study_group_keys,
)
from engine.reports.toxicity_pdf_report import build_external_validation_pdf_report, build_toxicity_pdf_report


SMILES = [
    "CCO", "CCCO", "CCCCO", "CC(C)O", "CCN", "CCCN", "CCCCN",
    "CC(=O)O", "CCC(=O)O", "CCCC(=O)O", "c1ccccc1", "Cc1ccccc1",
    "Oc1ccccc1", "Nc1ccccc1", "Clc1ccccc1", "Brc1ccccc1", "CC(=O)N",
    "CCC(=O)N", "CCOC", "CCCOC", "CCS", "CCCS", "CC#N", "CCC#N",
    "C1CCCCC1", "C1CCCC1", "C1CCOCC1", "c1ccncc1", "c1ccoc1",
    "c1ccsc1", "CC(=O)OCC", "CC(C)C", "CC(C)CC", "CCCCCC",
    "CC(C)CO", "CC(C)CN", "CC(C)C(=O)O", "CC(C)C(=O)N",
    "O=C1CCCCC1", "O=C1CCOCC1", "NCCO", "NCCN", "OCCO", "OCCCO",
    "COC", "COCC", "CCCl", "CCBr", "CCF", "C=CC", "C#CC",
]


def make_rows():
    # Synthetic labels are used only to exercise software paths. They are not
    # a toxicology dataset and must never be presented as scientific evidence.
    return [{"smiles": smiles, "endpoint": str(index % 2)} for index, smiles in enumerate(SMILES)]


class ToxicityResearchTests(unittest.TestCase):
    def test_csv_templates_and_parser(self):
        with self.assertRaises(ValueError):
            parse_csv_bytes(dataset_template_csv())
        self.assertEqual(parse_alert_csv(alert_template_csv()), [])
        data = b"smiles,label,unused\nCCO,1,large-column-value\nCCN,0,other\n"
        self.assertEqual(csv_headers(data), ["smiles", "label", "unused"])
        headers, rows = parse_csv_bytes(data, selected_columns={"smiles", "label"})
        self.assertEqual(headers, ["smiles", "label", "unused"])
        self.assertEqual(set(rows[0]), {"smiles", "label"})

    def test_dataset_cleaning_and_conflicting_duplicates(self):
        rows = make_rows()
        rows.extend([
            {"smiles": "OCC", "endpoint": "1"},  # same structure as CCO, conflicting label
            {"smiles": "not-a-smiles", "endpoint": "0"},
            {"smiles": "CCO", "endpoint": "0"},  # same-label duplicate or conflict depending on first row
        ])
        prepared = prepare_binary_dataset(rows, "smiles", "endpoint", "1", "0")
        self.assertGreater(prepared["counts"]["valid_unique_compounds"], 30)
        self.assertGreaterEqual(prepared["counts"].get("invalid_smiles", 0), 1)
        self.assertIn("positive_label", prepared)
        self.assertTrue(prepared_dataset_csv(prepared).startswith(b"\xef\xbb\xbf"))

    def test_model_training_prediction_and_scaffold_separation(self):
        prepared = prepare_binary_dataset(make_rows(), "smiles", "endpoint", "1", "0")
        bundle = train_toxicity_model(
            prepared,
            endpoint_name="Synthetic software-test endpoint",
            endpoint_definition="Synthetic labels for unit tests only",
            data_source="Unit-test fixture, not experimental data",
            split_strategy="scaffold",
            model_type="Random Forest",
        )
        self.assertIn("balanced_accuracy", bundle["metrics"])
        self.assertIn("roc_auc", bundle["metrics"])
        self.assertFalse(set(bundle["train_scaffolds"]) & set(bundle["test_scaffolds"]))
        self.assertFalse(set(bundle["train_scaffolds"]) & set(bundle["calibration_scaffolds"]))
        self.assertFalse(set(bundle["calibration_scaffolds"]) & set(bundle["test_scaffolds"]))
        self.assertIn("empirical_coverage", bundle["conformal_metrics"])
        self.assertEqual(bundle["requested_model_type"], "Random Forest")
        self.assertEqual(bundle["model_selection"]["selected_model"], "Random Forest")
        self.assertTrue(bundle["model_selection"]["candidate_results"])
        self.assertIn("sigmoid", bundle["probability_calibration"].lower())
        self.assertTrue(all(0.0 <= value <= 1.0 for value in bundle["conformal_thresholds"].values()))
        self.assertTrue(0.0 <= bundle["conformal_metrics"]["empirical_coverage"] <= 1.0)
        pdf_bytes = build_toxicity_pdf_report(bundle, application_version="0.9.11")
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        pdf_text = "\n".join(page.get_text() for page in fitz.open(stream=pdf_bytes, filetype="pdf"))
        self.assertIn("Application version: 0.9.11", pdf_text)
        self.assertIn("Toxicity Model Evaluation", pdf_text)
        self.assertIn("Held-out test metrics", pdf_text)
        self.assertIn("Split-conformal prediction diagnostics", pdf_text)
        self.assertIn("Cross-validated algorithm comparison", pdf_text)
        result = predict_smiles(bundle, "CCO")
        self.assertTrue(result["valid"])
        self.assertIn("nearest_training_similarity", result)
        self.assertIn("conformal_prediction_set_labels", result)
        self.assertIsNotNone(result["ensemble_tree_disagreement_sd"])
        self.assertIn("sigmoid-calibrated", result["warning"])
        self.assertGreaterEqual(result["conformal_set_size"], 0)
        self.assertLessEqual(result["conformal_set_size"], 2)
        batch = predict_batch(bundle, ["CCO", "invalid-smiles"])
        self.assertTrue(batch[0]["valid"])
        self.assertFalse(batch[1]["valid"])


    def test_study_group_keys_keep_shared_publications_and_cross_study_compounds_together(self):
        records = [
            {"study_ids": ["S1"], "canonical_smiles": "CCO"},
            {"study_ids": ["S1", "S2"], "canonical_smiles": "CCN"},
            {"study_ids": ["S2"], "canonical_smiles": "CCC"},
            {"study_ids": ["S3"], "canonical_smiles": "CCCl"},
        ]
        groups = _study_group_keys(records)
        self.assertEqual(groups[0], groups[1])
        self.assertEqual(groups[1], groups[2])
        self.assertNotEqual(groups[2], groups[3])

    def test_study_split_rejects_missing_identifiers_and_insufficient_groups(self):
        with self.assertRaisesRegex(ValueError, "non-empty study/publication identifier"):
            _study_group_keys([{"study_ids": []}])
        with self.assertRaisesRegex(ValueError, "At least four distinct"):
            from engine.chemistry.toxicity import _make_three_way_split
            _make_three_way_split(
                np.asarray([0, 1] * 4, dtype=np.int8),
                np.asarray(["S1"] * 4 + ["S2"] * 4, dtype=object),
                "study", 0.25, 0.15, 42,
            )

    def test_study_grouped_model_training_preserves_study_components(self):
        rows = [
            {"smiles": smiles, "endpoint": str(index % 2), "study_id": f"STUDY-{index // 4}"}
            for index, smiles in enumerate(SMILES)
        ]
        prepared = prepare_binary_dataset(
            rows, "smiles", "endpoint", "1", "0", study_column="study_id"
        )
        self.assertEqual(prepared["counts"]["unique_studies"], 13)
        bundle = train_toxicity_model(
            prepared, endpoint_name="synthetic software test only",
            split_strategy="study", model_type="Random Forest",
        )
        self.assertIn("study-linked", bundle["split_grouping_method"])
        self.assertGreaterEqual(bundle["split_group_count"], 4)
        train_groups = set(bundle["train_split_groups"])
        calibration_groups = set(bundle["calibration_split_groups"])
        test_groups = set(bundle["test_split_groups"])
        self.assertFalse(train_groups & calibration_groups)
        self.assertFalse(train_groups & test_groups)
        self.assertFalse(calibration_groups & test_groups)

    def test_study_split_rejects_incomplete_study_metadata(self):
        rows = [
            {"smiles": smiles, "endpoint": str(index % 2), "study_id": "" if index == 0 else f"STUDY-{index // 4}"}
            for index, smiles in enumerate(SMILES)
        ]
        prepared = prepare_binary_dataset(
            rows, "smiles", "endpoint", "1", "0", study_column="study_id"
        )
        self.assertEqual(prepared["counts"]["rows_missing_study_id"], 1)
        with self.assertRaisesRegex(ValueError, "non-empty study ID on every retained source row"):
            train_toxicity_model(
                prepared, endpoint_name="synthetic software test only",
                split_strategy="study", model_type="Random Forest",
            )

    def test_random_split_and_small_class_failure(self):
        prepared = prepare_binary_dataset(make_rows(), "smiles", "endpoint", "1", "0")
        bundle = train_toxicity_model(
            prepared, endpoint_name="test", split_strategy="random_stratified"
        )
        self.assertEqual(bundle["split_strategy"], "random_stratified")
        with self.assertRaises(ValueError):
            prepare_binary_dataset(
                [{"smiles": "CCO", "endpoint": "1"}] * 4,
                "smiles", "endpoint", "1", "0"
            )

    def test_logistic_regression_pipeline_is_calibrated_and_predicts(self):
        prepared = prepare_binary_dataset(make_rows(), "smiles", "endpoint", "1", "0")
        bundle = train_toxicity_model(
            prepared,
            endpoint_name="Synthetic software-test endpoint",
            split_strategy="random_stratified",
            model_type="Logistic Regression",
        )
        self.assertEqual(bundle["model_type"], "Logistic Regression")
        self.assertEqual(bundle["model_selection"]["selected_model"], "Logistic Regression")
        prediction = predict_smiles(bundle, "CCO")
        self.assertTrue(prediction["valid"])
        self.assertGreaterEqual(prediction["model_score_positive_class"], 0.0)
        self.assertLessEqual(prediction["model_score_positive_class"], 1.0)

    def test_independent_external_validation_excludes_development_overlap(self):
        prepared = prepare_binary_dataset(make_rows(), "smiles", "endpoint", "1", "0")
        bundle = train_toxicity_model(
            prepared,
            endpoint_name="Synthetic software-test endpoint",
            endpoint_definition="Synthetic labels for unit tests only",
            data_source="Unit-test fixture; not experimental data",
            split_strategy="random_stratified",
            model_type="Random Forest",
        )
        external_smiles = [
            "CCOC(=O)N", "CCOC(=O)CC", "CCOC(=O)CCC", "CCOC(=O)C=C",
            "CCOC(=O)c1ccccc1", "CC(=O)Nc1ccccc1", "CCN(C)C", "CCNCC",
            "CC(C)COC", "CC(C)CCO", "CC1CCNCC1", "O=C1NCCO1",
            "c1ccc2[nH]ccc2c1", "c1ccc2occc2c1", "c1ccc2sccc2c1",
            "CCN(CC)CC", "COC(=O)CC", "COC(=O)CCC", "COC(=O)C=C",
            "O=C(O)CCCl",
        ]
        external_rows = [
            {"smiles": smiles, "label": "positive" if index % 2 else "negative"}
            for index, smiles in enumerate(external_smiles)
        ]
        external_rows.append({"smiles": "OCC", "label": "negative"})
        result = evaluate_external_dataset(
            bundle,
            external_rows,
            "smiles",
            "label",
            "positive",
            "negative",
            data_source="Independent synthetic software-test fixture",
        )
        self.assertEqual(result["counts"]["overlap_with_development_compounds"], 1)
        self.assertEqual(result["counts"]["external_unique_compounds"], len(external_smiles))
        self.assertEqual(result["metrics"]["n"], len(external_smiles))
        self.assertEqual(len(result["results"]), len(external_smiles))
        self.assertIn("roc_auc", result["metrics"])
        self.assertIn("empirical_coverage", result["conformal_metrics"])
        self.assertIn("fraction_below_threshold", result["similarity_summary"])
        self.assertIn("split_grouping_method", result)
        self.assertEqual(result["split_grouping_method"], bundle["split_grouping_method"])
        self.assertTrue(external_validation_csv(result).startswith(b"\xef\xbb\xbf"))
        external_pdf = build_external_validation_pdf_report(result, application_version="0.9.8")
        self.assertTrue(external_pdf.startswith(b"%PDF"))
        external_pdf_text = "\n".join(
            page.get_text() for page in fitz.open(stream=external_pdf, filetype="pdf")
        )
        self.assertIn("Application version: 0.9.8", external_pdf_text)
        self.assertIn("External held-out metrics", external_pdf_text)
        self.assertIn("External held-out metrics", external_pdf_text)

    def test_external_validation_rejects_only_one_remaining_class(self):
        prepared = prepare_binary_dataset(make_rows(), "smiles", "endpoint", "1", "0")
        bundle = train_toxicity_model(
            prepared, endpoint_name="Synthetic software-test endpoint",
            split_strategy="random_stratified",
        )
        with self.assertRaisesRegex(ValueError, "at least one positive and one negative"):
            evaluate_external_dataset(
                bundle,
                [{"smiles": "CCOC(=O)N", "label": "positive"}],
                "smiles", "label", "positive", "negative",
            )

    def test_source_attributed_smarts_alerts(self):
        with self.assertRaisesRegex(ValueError, "non-empty fields: source"):
            parse_alert_csv(b"alert_name,smarts,source\nAlcohol,[OX2H],\n")
        rows = [{
            "alert_name": "Alcohol group",
            "smarts": "[OX2H]",
            "source": "User supplied alert source",
            "notes": "Example pattern only",
        }]
        results = evaluate_smarts_alerts("CCO", rows)
        self.assertEqual(results[0]["status"], "matched")
        self.assertEqual(results[0]["source"], "User supplied alert source")
        invalid = evaluate_smarts_alerts("CCO", [{"alert_name": "bad", "smarts": "[", "source": "x"}])
        self.assertEqual(invalid[0]["status"], "invalid SMARTS")

    def test_toxicity_evidence_keeps_quote_and_page(self):
        evidence = toxicity_evidence_from_segments([{
            "page": 4,
            "text": "The compound showed IC50 = 2.5 µM in the cell assay. Cytotoxicity was assessed separately. The NOAEL was 50 mg/kg/day.",
        }])
        endpoint = next(item for item in evidence if item["evidence_type"] == "endpoint_mention")
        self.assertEqual(endpoint["endpoint"], "IC50")
        self.assertIn("2.5 µM", endpoint["candidate_value_and_unit"])
        self.assertEqual(endpoint["source_location"], "Page 4")
        self.assertIn("IC50", endpoint["quote"])
        named = toxicity_evidence_from_segments([{
            "page": 7,
            "text": "1,2-dichloroethane showed cytotoxicity in the reported assay.",
        }])
        self.assertIn("1,2-dichloroethane", named[0]["candidate_compounds"])
        self.assertEqual(named[0]["compound_association"], "same_sentence_candidate_only")
        noael = next(item for item in evidence if item.get("endpoint") == "NOAEL")
        self.assertIn("50 mg/kg/day", noael["candidate_value_and_unit"])
        self.assertTrue(toxicity_evidence_csv(evidence).startswith(b"\xef\xbb\xbf"))

    def test_toxicity_evidence_preserves_uploaded_artifact_identity(self):
        digest = "a" * 64
        evidence = toxicity_evidence_from_segments(
            [{"page": 3, "text": "Example compound A was mentioned in a cytotoxicity study."}],
            input_artifact_name="research-paper.pdf",
            input_artifact_sha256=digest,
        )
        self.assertTrue(evidence)
        self.assertEqual(evidence[0]["input_artifact_name"], "research-paper.pdf")
        self.assertEqual(evidence[0]["input_artifact_sha256"], digest)
        csv_text = toxicity_evidence_csv(evidence).decode("utf-8-sig")
        self.assertIn("input_artifact_name", csv_text.splitlines()[0])
        self.assertIn("research-paper.pdf", csv_text)
        self.assertIn(digest, csv_text)

    def test_toxicity_evidence_rejects_malformed_artifact_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "64-character hexadecimal"):
            toxicity_evidence_from_segments([], input_artifact_sha256="not-a-sha256")


if __name__ == "__main__":
    unittest.main()
