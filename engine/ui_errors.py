"""Privacy-conscious server-side logging for public application failures."""

import logging


_LOGGER = logging.getLogger("moleculetrace")


def log_operation_exception(operation: str, exc: Exception) -> None:
    """Log only a fixed operation label and exception type, never exception text or input data."""
    _LOGGER.error(
        "MoleculeTrace operation failed: %s (%s)",
        operation,
        type(exc).__name__,
    )
