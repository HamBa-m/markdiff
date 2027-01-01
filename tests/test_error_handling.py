"""Tests for global error handlers, upload limits, and subprocess timeouts."""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import MAX_TEMPLATE_BYTES, create_app
from backend.git_ops import GitError, WorkspaceGit
from backend.latex_export import LatexCompileError, compile_latex_to_pdf


def test_validation_error_returns_clean_json(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            workspace_dir=tmp_path,
            settings_path=tmp_path / "settings.json",
            log_dir=tmp_path / "logs",
        )
    )
    resp = client.post("/api/files", json={"filename": ""})
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "validation_error"
    assert "Invalid request" in body["detail"]


def test_oversized_template_upload_returns_413(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            workspace_dir=tmp_path,
            settings_path=tmp_path / "settings.json",
            log_dir=tmp_path / "logs",
        )
    )
    big_payload = b"%" + b"a" * MAX_TEMPLATE_BYTES
    resp = client.post(
        "/api/templates",
        files={"file": ("huge.sty", big_payload, "text/plain")},
    )
    assert resp.status_code == 413
    assert "5 MB" in resp.json()["detail"]


def test_git_timeout_and_missing_binary_raise_git_error(tmp_path: Path) -> None:
    git = WorkspaceGit(tmp_path)
    with patch(
        "backend.git_ops.subprocess.run",
        side_effect=FileNotFoundError("git"),
    ):
        with pytest.raises(GitError, match="not found on PATH"):
            git._run(["status"])

    with patch(
        "backend.git_ops.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd="git", timeout=30),
    ):
        with pytest.raises(GitError, match="timed out"):
            git._run(["status"])


def test_pdflatex_timeout_raises_latex_compile_error(tmp_path: Path) -> None:
    with (
        patch("backend.latex_export.find_pdflatex", return_value="pdflatex"),
        patch(
            "backend.latex_export.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="pdflatex", timeout=60),
        ),
    ):
        with pytest.raises(LatexCompileError, match="timed out after 60s"):
            compile_latex_to_pdf(
                r"\documentclass{article}\begin{document}x\end{document}", tmp_path
            )
