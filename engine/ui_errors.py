"""Safe server-side logging for application failures shown in the public UI."""

import logging
import traceback


_LOGGER = logging.getLogger("moleculetrace")


def log_operation_exception(operation: str, exc: Exception) -> None:
    """Log operation, exception type and stack only; omit exception text and input data."""
    stack = "".join(traceback.format_tb(exc.__traceback__))
    _LOGGER.error(
        "MoleculeTrace operation failed: %s (%s)\n%s",
        operation,
        type(exc).__name__,
        stack.rstrip(),
    )
