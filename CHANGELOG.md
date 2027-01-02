# Changelog

All notable changes to **MarkDiff** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.5.0] - 2027-01-02

### Added
- **Live System Status pill & modal** (PR #37 — `feat/server-status`): enriched `GET /api/health` with `uptime_seconds`, `pdflatex` / `bibtex` / `git` probes (`--version`, `3s` timeout), and active template/bibliography reporting; added a clickable **`● Online`** / **`● No pdflatex`** / **`● Offline`** pill in the status strip (polling every 30s while visible) and a **System Status** modal with latency, paths, versions, and **Re-check**.
- **Global Templates Registry (`main` / `bib` + `bibtex` + Custom Preamble)** (PR #35 — `feat/global-templates-and-project-mgmt`): added `backend/templates_registry.py` storing shared templates in `<workspace>/templates/` + `registry.json` (`name`, `type`, `options`, `preamble`). Supports `Edit` (`PUT /api/templates/{filename}`), `Delete` (auto-resets active Settings to `article` / `builtin`), `.cls` (`\documentclass[opts]{stem}`), `.sty` (`\documentclass{article}` + `\usepackage[opts]{stem}`), and `.bst` (`\bibliographystyle` + `\bibliography{references}` with real `pdflatex → bibtex → pdflatex → pdflatex` compilation). Removed the 9 hardcoded approximate venue presets in favor of **`Default (Standard Article)`** + user-uploaded templates.
- **Multi-author metadata & collapsible blocks** (PR #35 — `feat/global-templates-and-project-mgmt`): upgraded pinned `[0]` card to support multiple authors, multiple affiliations & emails per author (with auto-sizing textareas), deduplicated superscript numbering in Live Output and LaTeX/PDF export (native IJCAI `\affiliations`/`\emails` + universal fallback), plus per-card **collapse/expand chevron toggles** (`[0]`, `[1..N]`, `[R]`) persisted in `localStorage`.
- **Project Rename & Delete in `Open` modal** (PR #35 — `feat/global-templates-and-project-mgmt`): added `rename_project()` / `PATCH /api/projects/{id}` preserving `.git/` history and inline **Rename** / **Delete** buttons on every project row.
- **Rendered figure captions (`<figcaption>`)** (PR #35 — `feat/global-templates-and-project-mgmt`): `enhanceImagesWithCaptions()` wraps standalone `<img alt="...">` paragraphs in `<figure>` + `<figcaption>` with inline KaTeX math, bold, and italic rendering.
- **Table Import Modal (`.csv`, `.tsv`, `.txt`, `.xlsx`)** (PR #33 — `feat/table-import-modal`): added `backend/table_import.py` (stdlib `csv` with delimiter auto-detection + `openpyxl` read-only `.xlsx` parser with multi-sheet support, `10 MB` cap, and clear `.xls` guidance), `POST /api/tables/parse`, `frontend/js/table_import.js`, and a **`Tbl`** button + drag-and-drop trigger per block. Wide modal (`min(980px, 94vw)`) includes separator/sheet selectors, header row & bold-first-column toggles, alignment, decimal rounding, **max/min highlighting** by row or column (`Bold` or `Blue`/`Red` with `xcolor` export parity), caption, Markdown vs raw LaTeX `\begin{table}` (`booktabs` optional), and live preview. Live Output tables feature horizontal scrolling, sticky shaded headers, crisp borders, zebra striping, and `tabular-nums`.
- **Smart image paste/drop & clipboard TSV/CSV tables** (PR #32 — `feat/smart-paste`): paste screenshots or drag/drop images directly onto any block; paste TSV/CSV spreadsheet cells directly into Markdown tables (prioritized before clipboard bitmap images); added GFM Markdown table → LaTeX `\begin{tabular}` export in `backend/latex_export.py`.
- **Crisp offline SVG icons & smooth CSS transitions** (PR #31 — `feat/ui-icons-transitions`): added `frontend/js/icons.js` (Lucide-style 24×24 stroke icons, zero CDN) and unified transition/animation tokens with `prefers-reduced-motion` support.
- **App-level Undo/Redo snapshot stack** (PR #30 — `feat/undo-redo`): added `frontend/js/undo_redo.js` (`maxDepth: 50`), header `↶`/`↷` buttons, and global `Ctrl+Z` / `Ctrl+Y` (`Ctrl+Shift+Z`) covering both structural actions and debounced typing.
- **Lossless block slicing (`Split`, `Slice`, `Merge↑`)** (PR #29 — `feat/block-slicing`): added `frontend/js/block_slice.js` preserving fenced code blocks, display math, and heading-paragraph attachment with zero `.md` loss.
- **Pinned `[R]` References (BibTeX) block & `@key` citations** (PR #28 — `feat/references-block`): added `backend/bib.py` and `frontend/js/citations.js`, persisting `references.bib` per project repo with WhatsApp-style `@key` autocomplete, live `(Author, Year)` pills, and self-contained `\begin{thebibliography}` export.

### Fixed
- **LaTeX export polish** (PR #35 — `feat/global-templates-and-project-mgmt`): always emits `\usepackage{booktabs}`, `\usepackage{url}` (`\urlstyle{same}`), and `\usepackage[hidelinks]{hyperref}`; keeps consecutive sliced Abstract blocks (regardless of sidecar narrative titles) inside one `\begin{abstract} ... \end{abstract}` until the next Markdown heading; guarded `<img alt="...">` placeholders in both `renderEditedSpansAsMarkdown` and `renderMathAndCodeInHtml`.
- **Unescaped template literal backslashes** (PR #35 — `feat/global-templates-and-project-mgmt`): escaped `\\usepackage` / `\\pdfpagewidth` in JS template literals so `app.js` loads cleanly in all browsers.

### Changed
- **Dependencies:** Added `openpyxl>=3.1.0` to `requirements.txt` for modern Excel (`.xlsx`) table imports (automatically installed in both GitHub Actions CI jobs via `requirements-dev.txt`).
- **License:** Replaced placeholder `MIT-NC` (non-commercial) text with the exact verbatim [MIT + No Capture License (`MITNC-1.1`)](https://github.com/the-shop/mitnc) (`LicenseRef-MITNC-1.1`) and updated license badges/references in `README.md`, `docs/index.md`, and `docs/_sidebar.md`.

## [0.4.0] - 2027-01-01

### Added
- **Notification Center** (PR #21 — `feat/notification-center`): added `frontend/js/notifications.js` with a menubar **Bell** icon + unread count badge, popover history drawer (**All** / **Errors** / **Clear**, timestamps, severity dots, **Details** button for long errors), and bottom-right corner toast stack (auto-dismissing `success`/`info`/`warning`; sticky `error`). Skips noisy layout/sync/theme toggles.
- **Live word count** (PR #20 — `feat/word-count`): added per-block badges (`42w`) in each block header and total draft count (`418 words`) in the status strip, stripping fenced code blocks and image markdown URLs.
- **Documentation site & GitHub Pages** (PR #17, #18, #19 — `docs/project-docs`, `fix/gh-pages-rendering`, `docs/docsify-theme`): added `docs/index.md`, `docs/USER_GUIDE.md`, `docs/ARCHITECTURE.md`, `docs/API.md`, and `docs/CONTRIBUTING.md`, upgraded to a zero-build **Docsify** SPA (`docs/.nojekyll`, `docs/index.html`, `docs/_sidebar.md`) with left sidebar, instant search, dark/light toggle, copy-code buttons, Prism syntax highlighting, and theme-aware Mermaid diagrams.

### Fixed
- **Notification drawer outside-click bug** (PR #21 — `feat/notification-center`): stopped click propagation inside `#notif-drawer` so clicking **Errors** / **All** / **Clear** no longer closes the drawer (caught by Playwright E2E).

## [0.3.0] - 2027-01-01

### Added
- **Structured logging system** (PR #14 — `feat/logging-system`): console + rotating file handler (`logs/markdiff.log`, 5 MB × 3 backups, gitignored) with format `timestamp | LEVEL   | module | message`, request timing middleware (skipping successful `/static/*` hits), Git & `pdflatex` timing/error logging, dynamic `log_level` setting (`DEBUG`/`INFO`/`WARNING`/`ERROR`), `GET /api/logs?tail=200`, and an in-app **View Logs** modal inside **Settings**.
- **Hardened error handling** (PR #15 — `feat/error-handling`): global FastAPI handlers for `RequestValidationError` (`422`) and unhandled `Exception` (`500`, logging full traceback to `logs/markdiff.log` without leaking raw tracebacks to the client), `FileNotFoundError` & `subprocess.TimeoutExpired` guards in `git_ops.py` (`30s`) and `latex_export.py` (`60s`), chunked upload size caps returning HTTP `413` (`25 MB` figures, `5 MB` templates), **Error Details** modal with **Copy Error** and **View Logs**, `beforeunload` unsaved/failed-save guard, and global `window.error` / `unhandledrejection` hooks.
- **Playwright E2E UI test suite & full CI** (PR #15 — `feat/error-handling`): added `tests/test_ui_e2e.py` (uses locally installed Chrome offline or bundled Chromium in CI) and a parallel `Playwright E2E UI Tests` job in `.github/workflows/ci.yml`.

### Fixed
- **Missing-`pdflatex` error visibility** (PR #15 — `feat/error-handling`): lowered the `Error Details` modal threshold in `app.js` from `> 120` to `> 90` characters so single-line missing-`pdflatex` errors open in the persistent modal instead of a disappearing toast.

## [0.2.0] - 2027-01-01

### Added
- **LaTeX math autocomplete & cheat-sheet** (PR #11 — `feat/latex-autocomplete-cheatsheet`): offline `frontend/js/latex_helper.js` powered by vendored KaTeX; autocomplete triggers strictly inside `$...$` / `$$...$$` on `\` with live symbol previews (`↑`/`↓`, `Tab`/`Enter` placing cursor inside `{}`, `Esc` dismiss), plus a top menubar **∑ Help** searchable, categorized cheat-sheet modal with click-to-insert or copy.
- **Settings modal** (PR #4 — `feat/settings-modal`): local persistence in gitignored `.markdiff-settings.json` via `GET`/`PUT /api/settings` covering workspace folder path (with restart notice), default LaTeX/PDF author, Git author name/email, `pdflatex` path override, auto-save debounce delay, editor spellcheck toggle, and *Reset UI Defaults*.
- **Venue LaTeX/PDF output presets** (PR #4 — `feat/settings-modal`): built-in draft presets for `Standard Article`, `NeurIPS`, `ICLR`, `ICML`, `IJCAI`, `AAAI`, `ECAI`, `AAMAS`, `ACM`, and `IEEE Conference`, with automatic `.cls` detection from `templates/` and clean draft fallback when official venue classes are absent.
- **Offline venue templates manager** (PR #5 — `feat/templates-ui-upload`): auto-created `templates/` directory, `GET`/`POST`/`DELETE /api/templates` with extension validation (`.sty`, `.cls`, `.bst`, `.def`, `.clo`, `.bbx`, `.cbx`) and path-traversal protection, plus a standalone **Templates** menubar button with drag-and-drop and click-to-select upload.
- **Project-per-folder draft repositories** (PR #6 — `feat/project-per-folder`): every new draft creates an isolated `papers/<slug>/` folder with its own `.git/`, single `.md` file, `.markdiff/<slug>.json`, `figures/`, and `templates/`. Added `backend/projects.py`, project-scoped `/api/projects/...` endpoints, `/project-figures/{id}/{file}`, branch display, and legacy flat-draft compatibility under **Open**.
- **Interactive tutorial draft** (PR #6 — `feat/project-per-folder`): replaced seeded `sample_paper.md` with a 6-block quick-start and Markdown/LaTeX/diff typing guide.
- **Persistent pinned `[0]` paper metadata block** (PR #8 — `feat/paper-metadata-block`): undeletable first card storing **Title**, **Author**, **Author Email**, and **Date** inside sidecar `.markdiff/<name>.json` (keeping `.md` clean), rendered as a centered paper header in **Live Output**, restored on Git `Revert`, and wired into LaTeX/PDF export (`\title`, `\author` with `\texttt{email}`, `\date`).

### Changed
- **Panel headings & commit badge** (PR #7 — `fix/panel-headers`): simplified headings to **Draft** / **Live Output**, kept both panel headers single-line aligned, and truncated long commit messages in `.baseline-badge` with ellipsis and hover tooltip.
- **Preview readability** (PR #7 — `fix/panel-headers`): switched `.preview-content` from Georgia serif to crisp sans-serif (`var(--sans)`, `line-height: 1.7`).
- **Single-author label** (PR #9 — `fix/single-author-label`): simplified `AUTHOR(S)` → `Author` (`Author name`) in the pinned metadata block to match the single-author / single-email schema.
- **Documentation & release notes** (PR #10 — `chore/changelog-v0.2.0`, PR #12 — `docs/update-readme`): populated `v0.2.0` changelog entries and refreshed `README.md` with the full v0.2 feature set, workspace layout tree, keyboard shortcuts table, Windows check commands, and Built-in Tutorial Draft section.

### Fixed
- **Math/code rendering inside diff spans** (PR #11 — `feat/latex-autocomplete-cheatsheet`): extended `extractMathAndCode` in `diff_render.js` to run on `add`, `delete`, and `edit` prose spans (not only `legacy`), so newly added or edited inline/display equations render immediately with their diff highlight colors.
- **Blockquote & inline code styling** (PR #7 — `fix/panel-headers`): added left accent bar and surface tint for `blockquote`, plus subtle pill styling for inline `code`.

## [0.1.0] - 2026-12-30

### Added
- **FastAPI backend** (PR #1 — `feat/markdiff-mvp`): REST API and offline static frontend (`backend/app.py`, `backend/models.py`).
- **Plain Markdown + sidecar JSON manifest storage** (PR #1 — `feat/markdiff-mvp`): `.md` files remain clean without injected markers; block IDs and titles live in `papers/.markdiff/<name>.json` (`backend/storage.py`).
- **Isolated Git versioning** (PR #1 — `feat/markdiff-mvp`): workspace commits, history, and reverts run in `papers/.git`, isolated from the source repository (`backend/git_ops.py`).
- **4-color visual diff engine** (PR #1 — `feat/markdiff-mvp`): atomic tokenization preserving inline math (`$...$`), display math (`$$...$$`), and fenced code blocks; emits `legacy` (black), `add` (green), `delete` (red), and adjacent delete+insert `edit` (blue with previous-text tooltip) (`backend/diff_engine.py`).
- **LaTeX & PDF export** (PR #1 — `feat/markdiff-mvp`): deterministic Markdown → `.tex` converter and local `pdflatex` compilation pipeline with relative `figures/` support (`backend/latex_export.py`).
- **2-panel offline UI** (PR #1 — `feat/markdiff-mvp`): sticky top menubar with New, Open, Save As, Delete, Commit, Revert, View (`R/L ↔ U/D`), Sync Scroll, PDF, and LaTeX controls; Jupyter-style titled block editor; locally vendored KaTeX (+ fonts), Marked, and Highlight.js.
- **Automated test suite** (PR #1 — `feat/markdiff-mvp`): unit and API integration tests covering storage, diff engine, Git operations, LaTeX export, and FastAPI endpoints (`tests/`).
- **Dark mode, font controls & auto-sizing** (PR #2 — `feat/ui-polish-darkmode-scroll`): dark mode toggle (with black `MΔ` logo badge), independent per-panel `A−`/`A+` font controls (`10px`–`28px`), and automatic block textarea sizing.
- **Repository polish & CI** (PR #3 — `chore/ci-license-docs`): GitHub Actions CI (`.github/workflows/ci.yml`), `LICENSE` (`MIT-NC`), Linux installation guide, README badges, `AGENTS.md`, and `CHANGELOG.md`.

### Fixed
- **Left-panel scrolling** (PR #2 — `feat/ui-polish-darkmode-scroll`): added `flex-shrink: 0` to `.block-card` and `.preview-card` so cards overflow `.panel-body` instead of compressing vertically.
- **Scroll synchronization** (PR #2 — `feat/ui-polish-darkmode-scroll`): switched `scroll_sync.js` from `offsetTop` to `getBoundingClientRect()` relative to each scroll container, increased lock debounce, and added explicit top/bottom edge snapping.
- **Edited block rendering** (PR #2 — `feat/ui-polish-darkmode-scroll`): kept Markdown headings, lists, bold formatting, KaTeX math, and Highlight.js code blocks rendered inside edited blocks (including extracting math/code from merged `legacy` prose spans).
- **Static asset caching** (PR #2 — `feat/ui-polish-darkmode-scroll`): added `Cache-Control: no-store` middleware for `/` and `/static/*` and cache-busted ES module import URLs (`?v=2`).
