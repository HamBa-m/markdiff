# AGENTS.md

Operational guide for AI coding agents and contributors working on **MarkDiff**.

## Architecture Overview
- **Backend (`backend/`):** Python 3.10+ FastAPI server serving both REST endpoints (`/api/...`) and static frontend assets (`/static/...`, `/figures/...`).
  - `models.py` — Pydantic request/response schemas.
  - `storage.py` — Plain, untouched `.md` files paired with sidecar JSON manifests in `papers/.markdiff/<stem>.json`. Figures stored separately in `papers/figures/`.
  - `git_ops.py` — Isolated Git repository wrapper operating on `papers/.git` (never touches MarkDiff's own source repository).
  - `diff_engine.py` — Token-level diff engine using atomic tokens for inline math (`$...$`), display math (`$$...$$`), and fenced code blocks. Emits 4 states: `legacy` (black), `add` (green), `delete` (red), `edit` (blue, adjacent delete+insert heuristic).
  - `latex_export.py` — Deterministic Markdown → `.tex` converter and local `pdflatex` compiler.
  - `app.py` — FastAPI app factory (`create_app`), `Cache-Control: no-store` middleware for `/` and `/static/*`, and sample draft seeding.
- **Frontend (`frontend/`):** Zero-build vanilla HTML/CSS/ES modules with 100% offline vendored assets under `frontend/vendor/` (KaTeX + fonts, Marked, Highlight.js).
  - **Never** add CDN URLs or external network dependencies.
  - Keep `app.js` DOM auto-sizing (`autoSize`) running *after* mounting textareas into the DOM.
  - Keep `diff_render.js` extracting math/code from merged `legacy` prose spans before passing edited block Markdown to `marked`.
  - Keep `scroll_sync.js` using `getBoundingClientRect()` relative to each scroll container (not `offsetTop`).
- **Workspace (`papers/`):** User data directory (gitignored in the source repo) with its own `.git` repo.

## Coding Conventions
- **Python formatting:** `black` (`line-length = 88`, configured in `pyproject.toml`).
- **JavaScript:** Vanilla ES modules; check syntax with `node --check`.
- **Git workflow:** Feature/chore branches with clean, focused commits and PRs against `main`. Do **not** commit `papers/` or `.venv/`.
- **Do not touch** `design.md` unless explicitly asked — it is authored manually.

## Required Verification Before Committing
```bash
black --check backend tests
pytest -v
for file in frontend/js/*.js; do node --check "$file"; done
```

On Windows with the project virtual environment:
```powershell
.\.venv\Scripts\black.exe --check backend tests
.\.venv\Scripts\pytest.exe -v
```

## Notes for Agents
- Keep changes minimal, transparent, and modular. Avoid silent assumptions on architecture or user data semantics—ask when underspecified.
- Do not modify `frontend/vendor/` unless upgrading bundled offline dependencies.
