"""Tests for structured logging configuration and `/api/logs` endpoint."""

import logging
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.logging_config import (
    configure_logging,
    normalize_log_level,
    read_log_tail,
)


def test_normalize_log_level() -> None:
    assert normalize_log_level("debug") == "DEBUG"
    assert normalize_log_level("WARNING") == "WARNING"
    assert normalize_log_level("invalid") == "INFO"
    assert normalize_log_level(None) == "INFO"


def test_configure_logging_writes_and_tails(tmp_path: Path) -> None:
    log_file = configure_logging(level="DEBUG", log_dir=tmp_path / "logs")
    assert log_file.is_file() or log_file.parent.is_dir()
    test_logger = logging.getLogger("markdiff.test")
    test_logger.debug("first debug entry")
    test_logger.info("second info entry")
    for handler in logging.getLogger("markdiff").handlers:
        handler.flush()

    lines = read_log_tail(log_file, tail=2)
    assert len(lines) == 2
    assert " | DEBUG   | markdiff.test | first debug entry" in lines[0]
    assert " | INFO    | markdiff.test | second info entry" in lines[1]


def test_logs_endpoint_and_runtime_level_setting(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    cfg = tmp_path / "settings.json"
    logs_dir = tmp_path / "logs"
    client = TestClient(
        create_app(workspace_dir=ws, settings_path=cfg, log_dir=logs_dir)
    )

    assert client.get("/api/health").status_code == 200
    resp = client.get("/api/logs?tail=50")
    assert resp.status_code == 200
    data = resp.json()
    assert data["level"] == "INFO"
    assert any("GET /api/health -> 200" in line for line in data["lines"])

    updated = client.put(
        "/api/settings",
        json={
            "workspace_dir": str(ws),
            "default_author": "Author",
            "git_author_name": "",
            "git_author_email": "",
            "pdflatex_path": "",
            "latex_preset": "article",
            "log_level": "WARNING",
            "autosave_delay_ms": 350,
            "spellcheck": False,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["settings"]["log_level"] == "WARNING"
    assert client.get("/api/logs").json()["level"] == "WARNING"
