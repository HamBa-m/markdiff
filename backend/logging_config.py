"""Structured logging configuration for MarkDiff.

Design decisions (1A, 2A, 3B):
- Logs to both console (stdout) and a rotating file (`logs/markdiff.log`, 5 MB x 3).
- Human-readable format: `timestamp | LEVEL   | module | message`.
- Supports dynamic runtime level updates (`DEBUG`/`INFO`/`WARNING`/`ERROR`)
  and safe tail reading for the in-app Logs viewer (`GET /api/logs?tail=200`).
"""

from __future__ import annotations

import logging
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_DIR = BASE_DIR / "logs"
LOG_FILENAME = "markdiff.log"
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
VALID_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


def normalize_log_level(level: str | None) -> str:
    """Return a valid uppercase log level string, defaulting to `INFO`."""
    cleaned = (level or "INFO").strip().upper()
    return cleaned if cleaned in VALID_LEVELS else "INFO"


def configure_logging(
    *,
    level: str = "INFO",
    log_dir: Path | None = None,
) -> Path:
    """Configure the `markdiff` logger hierarchy and return the active log file path."""
    resolved_dir = (log_dir or DEFAULT_LOG_DIR).resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    log_file = resolved_dir / LOG_FILENAME

    normalized = normalize_log_level(level)
    root_logger = logging.getLogger("markdiff")
    root_logger.setLevel(getattr(logging, normalized))
    root_logger.propagate = False

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # Avoid duplicating handlers if create_app() is called multiple times (e.g. tests).
    has_console = any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler)
        for h in root_logger.handlers
    )
    if not has_console:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        root_logger.addHandler(console)

    # Replace file handler if targeting a different log file path.
    existing_file_handlers = [
        h for h in root_logger.handlers if isinstance(h, RotatingFileHandler)
    ]
    matched = False
    for handler in existing_file_handlers:
        if Path(handler.baseFilename).resolve() == log_file:
            matched = True
        else:
            root_logger.removeHandler(handler)
            handler.close()

    if not matched:
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=MAX_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    return log_file


def set_log_level(level: str) -> str:
    """Dynamically change the `markdiff` logger level at runtime."""
    normalized = normalize_log_level(level)
    logging.getLogger("markdiff").setLevel(getattr(logging, normalized))
    return normalized


def read_log_tail(log_file: Path, tail: int = 200) -> list[str]:
    """Return up to the last `tail` lines from `log_file` safely."""
    bounded = max(1, min(int(tail), 2000))
    if not log_file.is_file():
        return []
    try:
        with log_file.open("r", encoding="utf-8", errors="replace") as fh:
            return [line.rstrip("\r\n") for line in deque(fh, maxlen=bounded)]
    except OSError:
        return []
