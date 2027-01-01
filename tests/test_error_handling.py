"""Tests for global error handlers, upload limits, and subprocess timeouts."""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import MAX_FIGURE_BYTES, MAX_TEMPLATE_BYTES, create_app
from backend.git_ops import GitError, WorkspaceGit
from backend.latex_export import (
    LatexCompileError,
    compile_latex_to_pdf,
    find_pdflatex,
)
from backend.logging_config import read_log_tail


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


def test_unhandled_500_returns_clean_json_and_logs_traceback(tmp_path: Path) -> None:
    logs_dir = tmp_path / "logs"
    app = create_app(
        workspace_dir=tmp_path,
        settings_path=tmp_path / "settings.json",
        log_dir=logs_dir,
    )

    @app.get("/api/_test_boom")
    def boom() -> None:
        raise RuntimeError("secret internal failure")

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/_test_boom")
    assert resp.status_code == 500
    body = resp.json()
    assert body["code"] == "internal_error"
    # Raw exception message / traceback must NOT leak to HTTP client.
    assert "secret internal failure" not in body["detail"]
    assert "Traceback" not in body["detail"]

    log_lines = read_log_tail(logs_dir / "markdiff.log", tail=100)
    joined = "\n".join(log_lines)
    assert "secret internal failure" in joined
    assert "Traceback" in joined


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


def test_oversized_figure_upload_returns_413(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            workspace_dir=tmp_path,
            settings_path=tmp_path / "settings.json",
            log_dir=tmp_path / "logs",
        )
    )
    big_payload = b"\x89PNG" + b"0" * MAX_FIGURE_BYTES
    resp = client.post(
        "/api/figures",
        files={"file": ("huge.png", big_payload, "image/png")},
    )
    assert resp.status_code == 413
    assert "25 MB" in resp.json()["detail"]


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


def test_pdflatex_missing_and_timeout_raise_latex_compile_error(tmp_path: Path) -> None:
    with patch("backend.latex_export.find_pdflatex", return_value=None):
        with pytest.raises(LatexCompileError, match="not found on PATH"):
            compile_latex_to_pdf(
                r"\documentclass{article}\begin{document}x\end{document}", tmp_path
            )

    with (
        patch("backend.latex_export.find_pdflatex", return_value="pdflatex"),
        patch(
            "backend.latex_export.subprocess.run",
            side_effect=FileNotFoundError("pdflatex"),
        ),
    ):
        with pytest.raises(LatexCompileError, match="Could not execute pdflatex"):
            compile_latex_to_pdf(
                r"\documentclass{article}\begin{document}x\end{document}", tmp_path
            )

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


def test_pdflatex_nonzero_exit_reports_log_tail(tmp_path: Path) -> None:
    tex = r"\documentclass{article}\begin{document}\undefinedcmdtest\end{document}"
    if find_pdflatex():
        with pytest.raises(LatexCompileError, match=r"pdflatex failed"):
            compile_latex_to_pdf(tex, tmp_path)
    else:
        fake = subprocess.CompletedProcess(
            args=["pdflatex"],
            returncode=1,
            stdout="! Undefined control sequence.\nl.1 \\undefinedcmdtest\n",
            stderr="",
        )
        with (
            patch("backend.latex_export.find_pdflatex", return_value="pdflatex"),
            patch("backend.latex_export.subprocess.run", return_value=fake),
        ):
            with pytest.raises(LatexCompileError, match="Undefined control sequence"):
                compile_latex_to_pdf(tex, tmp_path)
