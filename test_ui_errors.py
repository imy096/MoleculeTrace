import unittest

from engine.ui_errors import log_operation_exception


class SafeErrorLoggingTests(unittest.TestCase):
    def test_logs_operation_and_stack_without_exception_message(self):
        with self.assertLogs("moleculetrace", level="ERROR") as captured:
            try:
                raise RuntimeError("private internal detail")
            except RuntimeError as exc:
                result = log_operation_exception("document processing", exc)

        self.assertIsNone(result)
        self.assertIn("MoleculeTrace operation failed: document processing (RuntimeError)", captured.output[0])
        self.assertNotIn("private internal detail", captured.output[0])
        self.assertIn("test_logs_operation_and_stack_without_exception_message", captured.output[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
