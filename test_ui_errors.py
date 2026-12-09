import unittest

from engine.ui_errors import log_operation_exception


class SafeErrorLoggingTests(unittest.TestCase):
    def test_logs_operation_context_and_traceback_server_side(self):
        with self.assertLogs("moleculetrace", level="ERROR") as captured:
            try:
                raise RuntimeError("private internal detail")
            except RuntimeError as exc:
                result = log_operation_exception("document processing", exc)

        self.assertIsNone(result)
        self.assertIn("MoleculeTrace operation failed: document processing", captured.output[0])
        self.assertIn("RuntimeError: private internal detail", captured.output[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
