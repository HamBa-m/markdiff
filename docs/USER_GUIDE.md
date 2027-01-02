# User Guide

A practical workflow guide for drafting research papers with **MarkDiff**.

## 1. Getting Started

Start the local server and open `http://127.0.0.1:8000`:

```bash
uvicorn backend.app:app --reload --port 8000
```

On first launch, MarkDiff seeds **`papers/sample_paper.md`** — a 6-block interactive tutorial covering Markdown rules, LaTeX math, code snippets, 4-color diffs, figures, templates, and shortcuts.

## 2. Managing Multiple Drafts (Isolated Git Repos)

- Click **New** to create a new draft repository under `papers/<slug>/`. Each repo gets:
  - Its own `.git/` repository (independent branches, commits, and remotes)
  - A single pure Markdown file (`<slug>.md`)
  - Sidecar metadata (`.markdiff/<slug>.json`)
  - Isolated `figures/` and `templates/` folders
- Click **Open** to switch between **Draft Repositories** (showing branch, dirty/clean status, and last commit, with inline **Rename** and **Delete** buttons on every project row) and any **Legacy Flat Drafts** directly inside `papers/`.

## 3. Drafting with Titled Blocks

- **Block `[0]` (Pinned Multi-Author Metadata):** Always stays at the top of **Draft** (collapsible via the left chevron toggle). Fill in **Title**, **Date** (blank defaults to `\today`), and one or more **Authors** (`+ Add Author`), each with auto-sizing **Affiliations** (one per line) and **Emails** (one per line). Live Output renders a centered header with deduplicated superscript indices (`1`, `2,3`), and LaTeX/PDF export emits native IJCAI `\affiliations`/`\emails` or universal LaTeX.
- **Collapsible Blocks:** Every card (`[0]` Metadata, `[1..N]` Draft Blocks, `[R]` References) has a chevron toggle to collapse/expand it (persisted per paper in `localStorage`).
- **Content Blocks (`[1]`, `[2]`, …):** Give each block a short **core-idea title** (e.g., *Problem Formulation*, *Main Theorem*). Use **+ Add Block**, **↑ / ↓** to reorder, **Split** (`Ctrl+Shift+Enter`) to cut at the cursor, **Slice** to split a multi-paragraph section on blank lines (preserving code fences, `$$...$$` math, and heading attachment), **Merge↑** to recombine with the block above, and **×** to remove blocks. Block titles are stored only in sidecar JSON and exported as LaTeX comments — never printed in the PDF.
- **Undo / Redo:** Click **↶ / ↷** in the Draft header or press **`Ctrl+Z` / `Ctrl+Y`** (**`Ctrl+Shift+Z`**) to undo/redo both structural actions (`Slice`, `Split`, `Merge↑`, `Add`, `Delete`, `Move`, figure/table imports) and grouped typing edits (up to 50 snapshots).
- Textareas resize automatically as you type, switch fonts, or toggle layouts.
- Press **`Ctrl+S`** (`Cmd+S` on macOS) to save immediately and refresh the diff.

## 4. Scientific Notation & LaTeX Assistance

- **Inline math:** `$O(\sqrt{T \log T})$`
- **Display math:** wrap equations in `$$ ... $$`
- **Code snippets:** fenced blocks (```` ```python ... ``` ````) with offline Highlight.js syntax coloring
- **Blockquotes & inline code:** `> quote` renders with a left accent bar; `` `code` `` renders as a pill
- **Math autocomplete:** Type `\` **inside `$...$` or `$$...$$`** to open a floating popup with live KaTeX previews (`↑`/`↓` to navigate, `Tab`/`Enter` to insert with cursor placed inside `{}`, `Esc` to dismiss).
- **Cheat-sheet (`∑ Help`):** Click **∑ Help** in the top menubar to search and filter symbols (**Greek**, **Operators**, **Relations**, **Arrows**, **Fonts**, **Snippets**). Click any symbol to insert it at the active cursor (or copy if no block is focused).

## 5. Tracking Changes & Versioning

Changes are compared against the selected baseline commit (**Diff vs**, defaults to `HEAD`):

| Color | Meaning |
| --- | --- |
| **Black / Light** (`legacy`) | Unchanged text |
| **Green** (`add`) | Newly inserted text or block |
| **Blue** (`edit`) | Adjacent replacement (hover to see previous text) |
| **Red** (`delete`) | Removed text or deleted block |

- **Commit:** Saves a Git snapshot of your `.md`, sidecar manifest, `figures/`, and `templates/`.
- **Revert:** Opens commit history to **Diff** against any older snapshot or **Revert** back to it.

## 6. Figures, Venue Templates & Export

- **Figures:** Click **Fig** on any block header, paste a screenshot (`Ctrl+V`), or drag-and-drop an image file (up to **25 MB**). It is saved to `figures/` and inserted as `![Caption](figures/file.png)`. Live Output renders captions as styled `<figure>` + `<figcaption>` with inline KaTeX math (`$...$`), **bold**, and *italic*.
- **Tables (CSV / TSV / XLSX):** Drag-and-drop a `.csv`, `.tsv`, `.txt`, or `.xlsx` file onto any block (or click **Tbl**) to open the wide **Table Import Modal** with live preview. Configure separator or Excel sheet, **First row as header**, **Bold first column**, alignment (`l`/`c`/`r`), decimal rounding, **Highlight Values** (`Max`, `Min`, or `Both` by column or row, as **Bold** or **Blue (max) / Red (min)** with matching PDF `xcolor` export), optional caption, and output format (**Markdown table** or raw **LaTeX `\begin{table}`** with optional `booktabs`). Pasting TSV/CSV cells from a spreadsheet also converts directly to a Markdown table. Live Output renders wide tables with sticky headers, zebra striping, and horizontal scrolling. (Legacy binary `.xls` files should be saved as `.xlsx` or `.csv`.)

![Tables and References Demo](assets/tables-and-refs.gif)
- **References (`[R]` & `@key`):** Keep BibTeX entries in the pinned **`[R] References (BibTeX)`** card (`references.bib` in each project repo). Type `@` in any block to autocomplete keys, see live `(Author, Year)` pills, and export self-contained `\begin{thebibliography}` PDFs.
- **Global Templates (`Templates`):** Click **Templates** in the menubar (next to **LaTeX**) to upload, edit, or delete global `.cls`/`.sty` (**`main`**) and `.bst` (**`bib`**) templates stored in `<workspace>/templates/` + `registry.json` (up to **5 MB** each). Configure **Display Name**, **Type** (`main` / `bib`), optional **Class/Package Options** (e.g., `conference`, `sigconf`), and an optional **Custom Preamble** (e.g., `\pdfpagewidth=8.5in`, `\usepackage{times}`, `\linenumbers`).
- **Active Selection (`Settings`):** Pick **Main LaTeX Template** (`Default (Standard Article)` or any uploaded `main` template) and **Bibliography Style** (`Built-in (\begin{thebibliography})` or any uploaded `bib` `.bst` template). Selecting a `.bst` template automatically runs `pdflatex → bibtex → pdflatex → pdflatex` during PDF export.
- **Live System Status:** Click the status-strip pill (**`● Online`** / **`● No pdflatex`** / **`● Offline`**, auto-checking every 30s) to inspect **App Server** latency/uptime, **`pdflatex`**, **`bibtex`**, **`git`**, active templates, and trigger a **Re-check**.

![Templates, Multi-Author and System Status Demo](assets/templates-and-git.gif)
- **Export:** Click **LaTeX** to download a `.tex` script, or **PDF** to compile locally via `pdflatex`.

## 7. View Controls, Settings & Troubleshooting

- **Layout & Reading:** Toggle **View: R/L ↔ U/D**, **Sync: ON/OFF**, **Dark / Light**, and independent **A− / A+** font controls per panel (persisted in `localStorage`). Live per-block (`42w`) and total draft prose word counts appear in each block header and the status strip (excluding fenced code blocks and image URLs).
- **Notification Center:** Click the menubar **Bell** icon to inspect timestamped `success`, `info`, `warning`, and `error` events (**All** / **Errors** / **Clear**). Bottom-right toast cards auto-dismiss for normal updates while errors stay sticky until dismissed or opened.
- **Settings:** Configure workspace folder path, default LaTeX author, Git author name/email, venue preset, `pdflatex` path override, log level (`DEBUG`/`INFO`/`WARNING`/`ERROR`), auto-save delay, and spellcheck toggle.
- **Errors & Logs:** Long or fatal errors (such as `pdflatex` compile failures) open a persistent **Error Details** modal with **Copy Error** and **View Logs** buttons. Logs are saved to `logs/markdiff.log` (5 MB × 3 rotating backups).
