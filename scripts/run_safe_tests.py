"""Run all MoleculeTrace molecular, document, toxicology and release regression tests."""
from __future__ import annotations

import unittest

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main() -> int:
    loader = unittest.TestLoader()
    discovered = loader.discover(".", pattern="test_*.py")
    selected = unittest.TestSuite(flatten(discovered))
    result = unittest.TextTestRunner(verbosity=2).run(selected)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
