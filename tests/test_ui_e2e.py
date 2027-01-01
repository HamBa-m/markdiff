"""Automated headless browser UI tests for MarkDiff (uses Playwright in .venv).

Skipped automatically when Playwright is not installed (e.g. lightweight CI runs).
Uses the locally installed Chrome binary (`channel="chrome"`) when available so
tests run 100% offline without downloading Chromium.
"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

from backend.app import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_browser(p):
    """Launch headless Chrome via Playwright, falling back to bundled Chromium."""
    try:
        return p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        return p.chromium.launch(headless=True)


def _start_live_server(tmp_path: Path) -> tuple[str, uvicorn.Server, threading.Thread]:
    port = _find_free_port()
    app = create_app(
        workspace_dir=tmp_path / "ws",
        settings_path=tmp_path / "settings.json",
        log_dir=tmp_path / "logs",
    )
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started, "Uvicorn test server failed to start in time"
    return f"http://127.0.0.1:{port}", server, thread


def test_ui_core_flows_logs_and_error_modal(tmp_path: Path) -> None:
    base_url, server, thread = _start_live_server(tmp_path)
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page_errors: list[str] = []
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))

            page.goto(base_url, wait_until="networkidle")

            # 1. Core layout & headings render
            assert (
                page.locator(".panel-editor .panel-header span")
                .first.inner_text()
                .strip()
                .upper()
                == "DRAFT"
            )
            assert (
                page.locator(".panel-preview .panel-header span")
                .first.inner_text()
                .strip()
                .upper()
                == "LIVE OUTPUT"
            )
            assert page.locator("#btn-settings").is_visible()
            assert page.locator("#btn-templates").is_visible()
            assert page.locator("#btn-latex-help").is_visible()

            # 2. Dark mode toggle applies data-theme="dark"
            page.click("#btn-theme")
            assert (
                page.evaluate("document.documentElement.getAttribute('data-theme')")
                == "dark"
            )

            # 3. Create a new isolated draft repo
            page.click("#btn-new")
            page.fill("#new-fname", "e2e_draft")
            page.click("#modal-footer button.mb-primary")
            page.wait_for_selector("#meta-title-input")
            assert "e2e_draft" in page.inner_text("#active-filename")

            # 4. Settings -> View Logs opens Application Logs modal
            page.click("#btn-settings")
            page.wait_for_selector("#set-log-level")
            page.get_by_role("button", name="View Logs").click()
            page.wait_for_selector("pre.log-viewer")
            log_text = page.inner_text("pre.log-viewer")
            assert "MarkDiff started" in log_text
            page.click("#modal-close")

            # 5. Templates modal opens and closes cleanly
            page.click("#btn-templates")
            page.wait_for_selector("#template-dropzone")
            page.click("#modal-close")

            # 6. LaTeX Help modal opens and closes cleanly
            page.click("#btn-latex-help")
            page.wait_for_selector(".latex-help-grid")
            page.click("#modal-close")

            # 7. Pinned [R] References card + live @key citation rendering
            assert page.locator("#references-bib-input").is_visible()
            page.fill(
                "#references-bib-input",
                "@article{lin2020, author={Lin, Jieyu}, title={MARL Robustness}, journal={NeurIPS}, year={2020}}",
            )
            page.locator(".block-textarea").first.fill(
                r"See @lin2020 and $\undefinedcmd$"
            )
            page.wait_for_timeout(600)  # let auto-save + live diff render
            assert "(Lin, 2020)" in page.inner_text(".preview-content")
            assert "MARL Robustness" in page.inner_text(".references-card")

            # 7b. Slice -> Undo -> Redo -> Merge↑ on first block
            editable_cards = page.locator(
                ".block-card[data-block-id]:not([data-block-id='__meta__']):not([data-block-id='__references__'])"
            )
            initial_count = editable_cards.count()
            page.locator(".block-textarea").first.fill(
                r"See @lin2020 and $\undefinedcmd$" + "\n\nSecond paragraph."
            )
            page.locator(".block-card").nth(1).get_by_role(
                "button", name="Slice"
            ).click()
            assert editable_cards.count() == initial_count + 1
            page.click("#btn-undo")
            assert editable_cards.count() == initial_count
            page.click("#btn-redo")
            assert editable_cards.count() == initial_count + 1
            page.locator(".block-card").nth(2).get_by_role(
                "button", name="Merge↑"
            ).click()
            assert editable_cards.count() == initial_count
            # Ensure block [1] still holds the broken math for step 8
            first_ta = page.locator(".block-textarea").first
            assert r"$\undefinedcmd$" in first_ta.input_value()

            # 7c. Table Import Modal via Tbl button + CSV upload
            csv_path = tmp_path / "results.csv"
            csv_path.write_text(
                "Method,Score\nBaseline,0.80\nOurs,0.91\n", encoding="utf-8"
            )
            with page.expect_file_chooser() as fc_info:
                page.locator(".block-card").nth(1).get_by_role(
                    "button", name="Tbl"
                ).click()
            fc_info.value.set_files(str(csv_path))
            page.wait_for_selector(".table-import-modal", timeout=10000)
            assert "results.csv" in page.inner_text(".table-import-info")
            page.click("#btn-insert-table")
            assert "| Method | Score |" in first_ta.input_value()

            # 8. Broken LaTeX -> PDF click opens red Error Details modal
            page.click("#btn-export-pdf")
            page.wait_for_selector("pre.error-detail-box", timeout=20000)
            err_text = page.inner_text("pre.error-detail-box")
            assert "pdflatex failed" in err_text or "not found" in err_text
            assert page.get_by_role("button", name="Copy Error").is_visible()
            assert page.get_by_role("button", name="View Logs").is_visible()
            page.click("#modal-close")

            # No unexpected page errors occurred during normal flows (steps 1-7).
            assert page_errors == [], f"Unexpected page errors: {page_errors}"

            # 9. Global unhandledrejection hook opens Error Details modal
            page.evaluate(
                "() => { setTimeout(() => Promise.reject(new Error('e2e rejection — ' + 'x'.repeat(130))), 0); }"
            )
            page.wait_for_selector("pre.error-detail-box", timeout=5000)
            assert "e2e rejection" in page.inner_text("pre.error-detail-box")
            page.click("#modal-close")

            # 9. Notification Center bell badge, history drawer & Errors filter
            assert page.locator("#btn-notifications").is_visible()
            page.click("#btn-notifications")
            page.wait_for_selector("#notif-drawer:not(.hidden)")
            drawer_text = page.inner_text("#notif-drawer")
            assert "Created repo e2e_draft/" in drawer_text
            page.locator("#notif-drawer").get_by_role("button", name="Errors").click()
            assert "e2e rejection" in page.inner_text("#notif-drawer")
            page.locator("#notif-drawer").get_by_role("button", name="Clear").click()
            assert "No errors recorded." in page.inner_text("#notif-drawer")
            page.click("#btn-notifications")

            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
