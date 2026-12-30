# Changelog

All notable changes to **MarkDiff** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- **GitHub Actions CI** (`.github/workflows/ci.yml`) running `black --check`, `pytest -v`, and `node --check` on pushes and PRs to `main`.
- **MIT Non-Commercial License (`MIT-NC`)** in `LICENSE`.
- **Linux installation guide** (Debian/Ubuntu, Fedora/RHEL, Arch) and status badges (CI, License, Python 3.10+, Black) in `README.md`.
- **`AGENTS.md`** documenting repository architecture, offline invariants, coding conventions, and verification commands.
- **`CHANGELOG.md`** tracking project milestones.

## [0.1.0] - 2026-12-30

### Added (PR #1 — `feat/markdiff-mvp`)
- **FastAPI backend** (`backend/app.py`, `backend/models.py`) serving REST API and offline static frontend.
- **Plain Markdown + sidecar JSON manifest storage** (`backend/storage.py`): `.md` files remain clean without injected markers; block IDs and titles live in `papers/.markdiff/<name>.json`.
- **Isolated Git versioning** (`backend/git_ops.py`): workspace commits, history, and reverts run in `papers/.git`, isolated from the application source repository.
- **4-color visual diff engine** (`backend/diff_engine.py`): atomic tokenization preserving inline math (`$...$`), display math (`$$...$$`), and fenced code blocks; emits `legacy` (black), `add` (green), `delete` (red), and adjacent delete+insert `edit` (blue with previous-text tooltip).
- **LaTeX & PDF export** (`backend/latex_export.py`): deterministic Markdown → `.tex` converter and local `pdflatex` compilation pipeline with relative `figures/` support.
- **2-panel offline UI** (`frontend/`): sticky top menubar with New, Open, Save As, Delete, Commit, Revert, View (`R/L ↔ U/D`), Sync Scroll, PDF, and LaTeX controls; Jupyter-style titled block editor; locally vendored KaTeX (+ fonts), Marked, and Highlight.js.
- **Automated test suite** (`tests/`): unit and API integration tests covering storage, diff engine, Git operations, LaTeX export, and FastAPI endpoints.

### Added (PR #2 — `feat/ui-polish-darkmode-scroll`)
- **Dark mode toggle** persisted in `localStorage`, including theme-aware diff highlights, KaTeX text, Highlight.js tokens, and a black `MΔ` logo badge.
- **Independent panel font-size controls** (`A−`/`A+`, `10px`–`28px`, persisted in `localStorage`) for both Editor and Preview panels.
- **Automatic block textarea sizing** after DOM mount, with dynamic resize on input, font-size change, layout toggle, and window resize.

### Fixed (PR #2 — `feat/ui-polish-darkmode-scroll`)
- **Left-panel scrolling:** added `flex-shrink: 0` to `.block-card` and `.preview-card` so cards overflow `.panel-body` instead of compressing vertically.
- **Scroll synchronization:** switched `scroll_sync.js` from `offsetTop` to `getBoundingClientRect()` relative to each scroll container, increased lock debounce, and added explicit top/bottom edge snapping.
- **Edited block rendering:** kept Markdown headings, lists, bold formatting, KaTeX math, and Highlight.js code blocks rendered inside edited blocks (including extracting math/code from merged `legacy` prose spans).
- **Static asset caching:** added `Cache-Control: no-store` middleware for `/` and `/static/*` and cache-busted ES module import URLs (`?v=2`).
