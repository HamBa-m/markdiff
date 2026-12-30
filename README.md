# MarkDiff

[![CI](https://github.com/HamBa-m/markdiff/actions/workflows/ci.yml/badge.svg)](https://github.com/HamBa-m/markdiff/actions/workflows/ci.yml)
[![License: MIT-NC](https://img.shields.io/badge/License-MIT--NC-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

Lightweight, offline web application for drafting research papers in Markdown with visual 4-color diff tracking, Jupyter-style titled blocks, local Git versioning, scientific notation rendering, figure imports, LaTeX export, and local `pdflatex` PDF compilation.

## Features
- **Pure Markdown + sidecar manifests:** `.md` files stay untouched; block titles and IDs live in `papers/.markdiff/<name>.json`.
- **4-color visual diff:** Adjacent delete+insert replacement rendered in **blue** (`edit`), additions in **green** (`add`), deletions in **red** (`delete`), unchanged text in **black** (`legacy`). Math (`$...$`, `$$...$$`) and fenced code blocks are tokenized atomically.
- **2-panel synchronized workspace:** Block Editor | Live Rendered Diff Preview (toggleable Right/Left ↔ Up/Down) with block-anchor scroll sync.
- **Isolated Git versioning:** Commit history and reverts run in `papers/.git`, separate from MarkDiff's own source repository.
- **Offline scientific rendering:** KaTeX (+ fonts), Marked, and Highlight.js are vendored locally under `frontend/vendor/`.
- **Figures & Export:** Figures saved under `papers/figures/` with relative paths; built-in Markdown → `.tex` converter; PDF compiled via local `pdflatex`.
- **Dark mode & panel font controls:** Persisted in `localStorage` with independent `A−`/`A+` controls per panel.

## Installation

### Linux

1. Install system dependencies (`git`, Python venv, and `pdflatex` for PDF export):

   **Debian / Ubuntu:**
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip git texlive-latex-base texlive-latex-recommended texlive-latex-extra
   ```

   **Fedora / RHEL:**
   ```bash
   sudo dnf install -y python3 python3-pip git texlive-scheme-medium
   ```

   **Arch Linux:**
   ```bash
   sudo pacman -S --needed python python-pip git texlive-basic texlive-latex texlive-latexextra
   ```

2. Clone, create a virtual environment, and install Python packages:
   ```bash
   git clone https://github.com/HamBa-m/markdiff.git
   cd markdiff
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-dev.txt
   ```

3. Run MarkDiff:
   ```bash
   uvicorn backend.app:app --reload --port 8000
   ```
   Open `http://127.0.0.1:8000` in your browser.

### Windows

```powershell
git clone https://github.com/HamBa-m/markdiff.git
cd markdiff
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\uvicorn.exe backend.app:app --reload --port 8000
```

> Install [MiKTeX](https://miktex.org/) or TeX Live if you want local `pdflatex` PDF export.

## Configuration

Set `MARKDIFF_WORKSPACE` before starting `uvicorn` to use a custom papers directory instead of `./papers`:

```bash
export MARKDIFF_WORKSPACE=/path/to/your/papers
uvicorn backend.app:app --reload --port 8000
```

## Development Checks

```bash
black --check backend tests
pytest -v
for file in frontend/js/*.js; do node --check "$file"; done
```

## License

Licensed under the [MIT Non-Commercial License (MIT-NC)](LICENSE) — Copyright (c) 2026 Hamza Ba-mohammed.
