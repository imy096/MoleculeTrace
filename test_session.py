import json
import unittest

from engine.session import (
    SESSION_SCHEMA_VERSION,
    clear_model_dependent_session_results,
    restore_session_export,
)


class MoleculeTraceSessionTests(unittest.TestCase):

    def test_retraining_clears_predictions_and_external_validation_but_keeps_model(self):
        current_model = object()
        current_dataset = {"rows": 12}
        state = {
            "moleculetrace_toxicity_model_v090": current_model,
            "moleculetrace_toxicity_prepared_v090": current_dataset,
            "moleculetrace_toxicity_last_prediction_v090": {"valid": True},
            "moleculetrace_toxicity_batch_results_v090": [{"valid": True}],
            "moleculetrace_external_validation_result_v091": {"metrics": {"accuracy": 0.9}},
            "moleculetrace_external_validation_digest_v091": "old-dataset-digest",
        }
        clear_model_dependent_session_results(state)
        self.assertIs(state["moleculetrace_toxicity_model_v090"], current_model)
        self.assertIs(state["moleculetrace_toxicity_prepared_v090"], current_dataset)
        self.assertNotIn("moleculetrace_toxicity_last_prediction_v090", state)
        self.assertNotIn("moleculetrace_toxicity_batch_results_v090", state)
        self.assertNotIn("moleculetrace_external_validation_result_v091", state)
        self.assertNotIn("moleculetrace_external_validation_digest_v091", state)

    def test_current_session_export_restores_procedures_and_manual_edits(self):
        payload = {
            "prototype_version": "0.8.0",
            "export_type": "moleculetrace_session",
            "schema_version": SESSION_SCHEMA_VERSION,
            "document_summary": {"segments": 1, "pdf_pages": 1},
            "segments": [{"page": 1, "location": "PDF page 1", "text": "A synthesis procedure."}],
            "candidate_procedures": [{
                "procedure_id": "PROC-1",
                "procedure_text": "Original extracted text.",
                "reviewed_procedure_text": "Corrected reviewed text.",
                "review_status": "verified_against_source",
                "review_notes": "Checked against page 1.",
            }],
        }
        restored = restore_session_export(json.dumps(payload).encode("utf-8"))
        self.assertIsNotNone(restored)
        self.assertEqual(restored["candidate_procedures"][0]["reviewed_procedure_text"], "Corrected reviewed text.")
        self.assertEqual(restored["candidate_procedures"][0]["review_status"], "verified_against_source")

    def test_legacy_moleculetrace_export_is_supported(self):
        payload = {
            "prototype_version": "0.7.1",
            "schema_version": "1.0",
            "segments": [{"page": 2, "text": "Original source text."}],
            "candidate_procedures": [],
        }
        self.assertIsNotNone(restore_session_export(json.dumps(payload).encode("utf-8")))

    def test_unrelated_json_is_not_treated_as_session(self):
        self.assertIsNone(restore_session_export(b'{"title":"paper","values":[1,2,3]}'))

    def test_malformed_json_is_rejected(self):
        self.assertIsNone(restore_session_export(b"{not json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
