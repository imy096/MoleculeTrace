import json
from pathlib import Path
import unittest
from engine.session import (
    backfill_missing_structured_experiments,
    refresh_structured_experiments_if_older,
)


class StructuredSessionBackfillV065Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture_path = Path(__file__).parent / "tests" / "fixtures" / "sulfinamide_rc2_segments.json"
        cls.segments = json.loads(fixture_path.read_text(encoding="utf-8"))["segments"]

    def test_old_session_is_backfilled_without_losing_review_fields(self):
        procedures = [{
            "procedure_id": "PROC-B318652118",
            "heading": "Experimental",
            "source_page": 4,
            "review_status": "approved",
            "review_notes": "Verified by reviewer",
            "reviewed_procedure_text": "Human-edited procedure text",
        }]
        count = backfill_missing_structured_experiments(procedures, self.segments)
        self.assertEqual(count, 1)
        self.assertEqual(procedures[0]["review_status"], "approved")
        self.assertEqual(procedures[0]["review_notes"], "Verified by reviewer")
        self.assertEqual(procedures[0]["reviewed_procedure_text"], "Human-edited procedure text")
        self.assertEqual(procedures[0]["structured_backfill_engine_version"], "0.6.5")
        self.assertEqual(len(procedures[0]["structured_experiment"]["reaction_sequence"]), 3)

    def test_existing_structured_data_is_never_overwritten(self):
        original = {"schema_version": "old", "custom_review_value": "keep me"}
        procedures = [{
            "procedure_id": "PROC-B318652118",
            "heading": "Experimental",
            "source_page": 4,
            "structured_experiment": original,
        }]
        count = backfill_missing_structured_experiments(procedures, self.segments)
        self.assertEqual(count, 0)
        self.assertIs(procedures[0]["structured_experiment"], original)

    def test_empty_structured_object_is_backfilled(self):
        procedures = [{
            "procedure_id": "old-id",
            "heading": "Experimental",
            "source_page": 4,
            "structured_experiment": {},
        }]
        count = backfill_missing_structured_experiments(procedures, self.segments)
        self.assertEqual(count, 1)
        self.assertTrue(procedures[0]["structured_experiment"]["reagents_and_components"])


    def test_older_engine_session_refreshes_machine_records_but_keeps_previous(self):
        old_structured = {"schema_version": "1.0", "light_conditions": {"source_quote": "old truncated quote"}}
        procedures = [{
            "procedure_id": "PROC-B318652118",
            "heading": "Experimental",
            "source_page": 4,
            "structured_experiment": old_structured,
            "review_status": "approved",
            "review_notes": "Keep reviewer notes",
            "reviewed_procedure_text": "Keep human-edited text",
        }]
        count = refresh_structured_experiments_if_older(procedures, self.segments, "0.6.4")
        self.assertEqual(count, 1)
        self.assertIs(procedures[0]["structured_experiment_previous"], old_structured)
        self.assertIn("for 12 hours.", procedures[0]["structured_experiment"]["light_conditions"]["source_quote"])
        self.assertEqual(procedures[0]["structured_reprocessed_from_engine_version"], "0.6.4")
        self.assertEqual(procedures[0]["structured_reprocessed_engine_version"], "0.6.5")
        self.assertEqual(procedures[0]["review_status"], "approved")
        self.assertEqual(procedures[0]["review_notes"], "Keep reviewer notes")
        self.assertEqual(procedures[0]["reviewed_procedure_text"], "Keep human-edited text")

    def test_same_or_newer_engine_session_is_not_reprocessed(self):
        old_structured = {"schema_version": "future", "custom": "keep"}
        procedures = [{
            "procedure_id": "PROC-B318652118",
            "heading": "Experimental",
            "source_page": 4,
            "structured_experiment": old_structured,
        }]
        self.assertEqual(refresh_structured_experiments_if_older(procedures, self.segments, "0.6.5"), 0)
        self.assertIs(procedures[0]["structured_experiment"], old_structured)
        self.assertEqual(refresh_structured_experiments_if_older(procedures, self.segments, "0.7.0"), 0)
        self.assertIs(procedures[0]["structured_experiment"], old_structured)


if __name__ == "__main__":
    unittest.main()
