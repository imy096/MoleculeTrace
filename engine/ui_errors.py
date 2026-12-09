"""Safe server-side logging for application failures shown in the public UI."""

import logging


_LOGGER = logging.getLogger("moleculetrace")


def log_operation_exception(operation: str, exc: Exception) -> None:
    """Log traceback details server-side without exposing them to app visitors."""
    _LOGGER.error(
        "MoleculeTrace operation failed: %s",
        operation,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
