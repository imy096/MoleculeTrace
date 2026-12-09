"""Run regression tests for the distributed molecular/document workbench only."""
from __future__ import annotations

import unittest

EXCLUDED_MODULES = {
    "test_toxicity", "test_toxicity_regression", "test_model_selection",
    "test_model_project", "test_regression_project", "test_research_validation",
}


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main() -> int:
    loader = unittest.TestLoader()
    discovered = loader.discover(".", pattern="test_*.py")
    selected = unittest.TestSuite(
        test for test in flatten(discovered)
        if test.__class__.__module__.rsplit(".", 1)[-1] not in EXCLUDED_MODULES
    )
    result = unittest.TextTestRunner(verbosity=2).run(selected)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
