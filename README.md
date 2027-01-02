# MarkDiff

[![CI](https://github.com/HamBa-m/markdiff/actions/workflows/ci.yml/badge.svg)](https://github.com/HamBa-m/markdiff/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/HamBa-m/markdiff?color=blue)](https://github.com/HamBa-m/markdiff/releases/latest)
[![Docs](https://img.shields.io/badge/docs-hambam.top%2Fmarkdiff-2563eb.svg)](https://hambam.top/markdiff/)
[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

Lightweight, **100% offline** web application for drafting research papers in Markdown with visual 4-color diff tracking, Jupyter-style titled blocks, isolated per-draft Git repositories, scientific notation rendering, venue LaTeX/PDF export, and interactive math assistance.

![MarkDiff Demo](docs/assets/demo.gif)

> More clips: [Tables & References (`tables-and-refs.gif`)](docs/assets/tables-and-refs.gif) · [Multi-Author, Templates & System Status (`templates-and-git.gif`)](docs/assets/templates-and-git.gif)

## Features

- **Project-per-folder Git repositories:** Clicking **New** creates an isolated `papers/<slug>/` folder with its own `.git/`, single `.md` file, `.markdiff/<slug>.json`, `figures/`, and `references.bib`. Manage drafts (**Open**, **Rename**, **Delete**) directly from **Open**; existing flat drafts remain accessible too.
- **Pure Markdown + sidecar manifests:** `.md` files stay completely untouched with zero injected markers. Block titles, IDs, and paper metadata live in `.markdiff/<name>.json`.
- **Pinned `[0]` Multi-Author Metadata block:** Undeletable, collapsible header card for **Title**, **Date**, and **multiple authors** — each with auto-sizing **multiple affiliations** and **multiple emails**. Renders a centered paper header with deduplicated superscript indices (`1`, `2,3`) in **Live Output** and exports cleanly to native IJCAI `\affiliations`/`\emails` or universal LaTeX.
- **Collapsible blocks:** Chevron toggle on `[0]`, every content block (`[1..N]`), and `[R] References` (persisted per paper in `localStorage`).
- **4-color visual diff tracking:** Adjacent delete+insert replacements render in **blue** (`edit`, with previous text on hover), additions in **green** (`add`), deletions in **red** (`delete`), and unchanged text in **black** (`legacy`). Inline math (`$...$`), display math (`$$...$$`), and fenced code blocks stay rendered via KaTeX / Highlight.js even inside edited blocks.
- **2-panel synchronized workspace:** **Draft** (titled block editor with auto-sizing textareas and live per-block/total word count) and **Live Output** (rendered paper & diff), toggleable Right/Left ↔ Up/Down with block-anchor scroll synchronization.
- **LaTeX math autocomplete & cheat-sheet:** Typing `\` strictly inside `$...$` or `$$...$$` opens a floating autocomplete popup with live KaTeX previews (`↑`/`↓`, `Tab`/`Enter` accepts with cursor inside `{}`, `Esc` dismisses). The menubar **∑ Help** button opens a searchable, categorized cheat-sheet with click-to-insert.
- **Figures, Smart Tables & Venue Templates:** Import images per block (**Fig**, paste screenshot, or drag-and-drop) into `figures/` with relative Markdown paths. Drag-and-drop `.csv`, `.tsv`, `.txt`, or `.xlsx` files (or click **Tbl**) to open the wide **Table Import Modal** (separator, Excel sheet selector, header/bold-first-column, alignment, decimal rounding, **max/min row or column highlighting** as bold or blue/red, caption, Markdown vs raw LaTeX `tabular` + `booktabs`), or paste spreadsheet TSV/CSV directly. Live Output renders wide tables with crisp grid borders, sticky headers, zebra striping, and horizontal scrolling. Upload official venue `.sty`, `.cls`, `.bst`, `.def`, `.clo`, `.bbx`, `.cbx` files via the standalone **Templates** button.
- **Pinned `[R]` References (BibTeX) & `@key` citations:** Keep a paper's BibTeX entries in `references.bib` inside its project repo with WhatsApp-style `@key` autocomplete, live `(Author, Year)` pills, and self-contained `\begin{thebibliography}` LaTeX/PDF export (no external `bibtex` binary required).
- **Lossless Block Slicing & Undo/Redo:** Slice long sections on blank lines (**Slice**), cut at the cursor (**Split** / `Ctrl+Shift+Enter`), recombine (**Merge↑**), and undo/redo both structural and text edits (`Ctrl+Z` / `Ctrl+Y`, **↶** / **↷**).
- **Crisp offline SVG icons & smooth transitions:** Lucide-style inline SVG icon set (`frontend/js/icons.js`) and unified CSS transition/animation tokens with `prefers-reduced-motion` support.
- **Global Templates & LaTeX/PDF export:** Built-in **`Default (Standard Article)`** layout plus a **Global Templates Registry** (`<workspace>/templates/` + `registry.json`) managed via **Templates**. Upload, edit, or delete **`main`** (`.cls` / `.sty`) and **`bib`** (`.bst`) templates with display name, class/package options, and optional **Custom Preamble** (e.g., `\pdfpagewidth`, `\usepackage{times}`, `\linenumbers`). Export includes `booktabs`, `url`, `hyperref[hidelinks]`, multi-block `\begin{abstract}`, and runs `pdflatex → bibtex → pdflatex → pdflatex` automatically when a `.bst` template is active (otherwise uses built-in `\begin{thebibliography}`).
- **Rendered figure captions:** Standalone `![Caption](figures/file.png)` images render as styled `<figure>` + `<figcaption>` with inline KaTeX math (`$...$`), **bold**, and *italic*.
- **Settings modal:** Persists workspace folder path, default LaTeX/PDF author, Git author name/email, selected venue preset, `pdflatex` path override, log level (`DEBUG`/`INFO`/`WARNING`/`ERROR`), auto-save debounce delay, and editor spellcheck toggle in gitignored `.markdiff-settings.json`.
- **Live System Status & Error Handling:** Clickable status-strip pill (`● Online` / `● No pdflatex` / `● Offline`, polling every 30s) opens a **System Status** modal reporting **App Server** latency/uptime, `pdflatex`, `bibtex`, `git` versions/paths, and active templates. Menubar **Bell** icon with unread badge and popover history drawer (**All** / **Errors** / **Clear**) paired with bottom-right corner toast cards (sticky errors with **Details**). Logs to console and rotating `logs/markdiff.log` (5 MB × 3 backups, gitignored) with an in-app **Settings → View Logs** viewer. Includes global `422`/`500` JSON handlers, `git`/`pdflatex` timeout guards, chunked upload caps (`25 MB` figures, `10 MB` tables, `5 MB` templates), and a `beforeunload` unsaved-edit guard.
- **Dark mode & panel font controls:** Persisted in `localStorage` with independent `A−`/`A+` controls (`10px`–`28px`) for both panels and styled blockquotes / inline code pills.
- **Built-in interactive tutorial:** First run seeds `papers/sample_paper.md` as a 6-block MarkDiff quick-start and typing guide.
- **Zero CDN dependencies:** KaTeX (+ fonts), Marked, and Highlight.js are vendored locally under `frontend/vendor/`.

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

### macOS

```bash
brew install python git
# Optional, for local pdflatex PDF export:
brew install --cask mactex-no-gui

git clone https://github.com/HamBa-m/markdiff.git
cd markdiff
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn backend.app:app --reload --port 8000
```

## Built-in Tutorial Draft

On first launch, MarkDiff automatically creates `papers/sample_paper.md` — a 6-block interactive tutorial covering titled blocks, Markdown typing rules, LaTeX math and code snippets, 4-color diff tracking, Git commits/reverts, figure imports, venue templates, and export shortcuts. Edit any word inside it to test live diff tracking right away.

## Workspace Layout

```text
papers/                       # Configurable via Settings or MARKDIFF_WORKSPACE
├── <draft_slug>/             # New drafts: isolated Git repo (1 .md per repo)
│   ├── .git/
│   ├── <draft_slug>.md       # Pure, untouched Markdown
│   ├── .markdiff/
│   │   └── <draft_slug>.json # Block titles, IDs, and paper metadata
│   ├── figures/              # Draft-scoped imported figures
│   └── templates/            # Draft-scoped venue .sty / .cls / .bst files
└── sample_paper.md           # Built-in 6-block tutorial draft
```

## Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+S` / `Cmd+S` | Save immediately and refresh diff |
| `Ctrl+Z` / `Cmd+Z` | Undo last edit or block action |
| `Ctrl+Y` / `Ctrl+Shift+Z` | Redo |
| `Ctrl+Shift+Enter` | Split current block at cursor |
| `@` (inside prose) | Open citation autocomplete (`@key`) |
| `\` (inside `$...$` / `$$...$$`) | Open LaTeX math autocomplete |
| `↑` / `↓` | Navigate autocomplete suggestions |
| `Tab` / `Enter` | Insert selected LaTeX command (cursor placed inside `{}`) |
| `Esc` | Dismiss autocomplete popup |

## Configuration

Set `MARKDIFF_WORKSPACE` before starting `uvicorn` to override the default `./papers` directory (or configure it inside the **Settings** modal):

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

On Windows with `.venv`:

```powershell
.\.venv\Scripts\black.exe --check backend tests
.\.venv\Scripts\pytest.exe -v
```

### Automated UI E2E Tests (Playwright)

`tests/test_ui_e2e.py` runs end-to-end checks in headless Chrome (`channel="chrome"`, offline) or bundled Chromium, and executes in parallel on GitHub Actions CI. It auto-skips if `playwright` is not installed locally:

```bash
pip install playwright
pytest tests/test_ui_e2e.py -v
```

## Known Limitations

- **Single-user, local-first:** No authentication, multi-user editing, or real-time collaboration.
- **LaTeX tables:** Markdown tables render in **Live Output**, but `latex_export.py` does not yet convert them to `\begin{tabular}`.
- **Clean PDF export only:** Visual 4-color diff tracking lives in the web UI; exported `.tex`/PDF contains the clean draft.
- **Git remotes via CLI:** Local `Commit` and `Revert` are built in; `push`, `pull`, and branch switching are done via `git` inside each `papers/<slug>/` folder.

## Documentation

- **Live Docs Site:** [hambam.top/markdiff](https://hambam.top/markdiff/)
- [Documentation Home](docs/index.md)
- [User Guide](docs/USER_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Contributing](docs/CONTRIBUTING.md)
- [AGENTS.md](AGENTS.md) &middot; [CHANGELOG.md](CHANGELOG.md)

## License

Licensed under the [MIT + No Capture License (MITNC-1.1)](LICENSE) (`LicenseRef-MITNC-1.1`, [the-shop/mitnc](https://github.com/the-shop/mitnc)) — Copyright (c) 2026-2027 Hamza Ba-mohammed.
