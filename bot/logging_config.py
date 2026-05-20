"""
bot/logging_config.py
---------------------
Centralised logging configuration for the trading bot.

Features:
- Automatically creates the ``logs/`` directory if it does not exist.
- Writes all events to ``logs/trading.log`` (root logger).
- Writes MARKET order events to ``logs/market_order.log``.
- Writes LIMIT  order events to ``logs/limit_order.log``.
- Console handler emits ERROR+ but NEVER prints tracebacks (file-only).
- Consistent timestamp | level | message format across all handlers.
"""

import logging
import os
from pathlib import Path

# ── Constants ────────────────────────────────────────────────────────────────

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Named loggers for each order type — callers import these directly.
MARKET_LOGGER_NAME = "trading_bot.market"
LIMIT_LOGGER_NAME = "trading_bot.limit"
ROOT_LOGGER_NAME = "trading_bot"


# ── Setup function ────────────────────────────────────────────────────────────


def setup_logging(level: int = logging.DEBUG) -> None:
    """Configure all loggers and their handlers.

    Safe to call multiple times; existing handlers are cleared first to
    prevent duplicate log lines when the module is reloaded during tests.

    Args:
        level: Root logging level (default: DEBUG for file handlers).
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    # Console formatter strips tracebacks — they belong in the log file only.
    console_formatter = _NoTracebackFormatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    # ── Root trading_bot logger ──────────────────────────────────────────────
    root_logger = logging.getLogger(ROOT_LOGGER_NAME)
    root_logger.setLevel(level)
    root_logger.handlers.clear()

    # File handler — captures everything, including full tracebacks.
    _add_file_handler(root_logger, LOGS_DIR / "trading.log", formatter, level)

    # Console handler — ERROR+ only, NO tracebacks.
    # The CLI layer (utils.py) prints its own [ERROR] / [SUCCESS] banners;
    # this handler only catches truly unexpected library-level errors.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.ERROR)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # Prevent log records from bubbling up to the root Python logger.
    root_logger.propagate = False

    # ── MARKET order logger ──────────────────────────────────────────────────
    market_logger = logging.getLogger(MARKET_LOGGER_NAME)
    market_logger.setLevel(level)
    market_logger.handlers.clear()
    _add_file_handler(market_logger, LOGS_DIR / "market_order.log", formatter, level)

    # ── LIMIT order logger ───────────────────────────────────────────────────
    limit_logger = logging.getLogger(LIMIT_LOGGER_NAME)
    limit_logger.setLevel(level)
    limit_logger.handlers.clear()
    _add_file_handler(limit_logger, LOGS_DIR / "limit_order.log", formatter, level)


# ── Private helpers ───────────────────────────────────────────────────────────


class _NoTracebackFormatter(logging.Formatter):
    """Logging formatter that suppresses exception tracebacks.

    Used exclusively on the console (StreamHandler) so that raw stack traces
    never reach the user's terminal.  Full tracebacks are always written to
    the file handlers for debugging.
    """

    def formatException(self, exc_info: object) -> str:  # noqa: N802
        """Return an empty string — traceback goes to the log file only."""
        return ""

    def format(self, record: logging.LogRecord) -> str:
        """Format without appending exception info."""
        # Temporarily clear exc_info so the parent formatter skips it.
        saved_exc = record.exc_info
        record.exc_info = None
        try:
            result = super().format(record)
        finally:
            record.exc_info = saved_exc
        return result


def _add_file_handler(
    logger: logging.Logger,
    path: Path,
    formatter: logging.Formatter,
    level: int,
) -> None:
    """Attach a rotating-friendly FileHandler to *logger*."""
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(formatter)
    logger.addHandler(handler)


# ── Convenience getters ───────────────────────────────────────────────────────


def get_logger(name: str = ROOT_LOGGER_NAME) -> logging.Logger:
    """Return a named child of the root trading_bot logger.

    Args:
        name: Dotted logger name (e.g. ``"trading_bot.client"``).

    Returns:
        Configured :class:`logging.Logger` instance.
    """
    return logging.getLogger(name)
