# Contributing

Thank you for contributing to **MarkDiff**! This guide covers local setup, code conventions, and required verification.

## Prerequisites

- **Python** 3.10+ (3.12 recommended)
- **Git** CLI on `PATH`
- **Node.js** 20+ (used for `node --check` JS syntax verification)
- **Optional:** MiKTeX or TeX Live (`pdflatex`) for testing PDF compilation
- **Optional:** Google Chrome (or Playwright Chromium) for local E2E UI tests

## Local Setup

```bash
git clone https://github.com/HamBa-m/markdiff.git
cd markdiff
python3 -m venv .venv
source .venv/bin/activate      # Windows: .\.venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn backend.app:app --reload --port 8000
```

To run the headless browser E2E test suite locally:

```bash
pip install playwright
pytest tests/test_ui_e2e.py -v
```

*(Uses your locally installed Chrome via `channel="chrome"` offline, falling back to Playwright Chromium.)*

## Required Checks Before Opening a PR

GitHub Actions CI (`.github/workflows/ci.yml`) runs two parallel jobs on every push and PR to `main`:

1. **`Format, Tests & JS Syntax`**
   ```bash
   black --check backend tests
   pytest -v
   for file in frontend/js/*.js; do node --check "$file"; done
   ```
2. **`Playwright E2E UI Tests`**
   ```bash
   pytest tests/test_ui_e2e.py -v
   ```

## Core Invariants

- **100% Offline:** Never add CDN URLs or external network dependencies. Vendored libraries live in `frontend/vendor/`.
- **Clean `.md` Files:** Never inject MarkDiff markers or frontmatter into user `.md` files — store structural metadata in `.markdiff/<stem>.json`.
- **Isolated User Repos:** Draft Git operations run inside `papers/<slug>/.git` (or `papers/.git` for legacy flat drafts), never against MarkDiff's own source repository.
- **Formatting:** Python code uses `black` (`line-length = 88`, configured in `pyproject.toml`).
- **Git Hygiene:** Do not commit `papers/`, `.venv/`, `logs/`, or `.markdiff-settings.json`. Use focused feature/fix/docs branches with clean PRs against `main`.

See [AGENTS.md](../AGENTS.md) for additional architectural notes.
