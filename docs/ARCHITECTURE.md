# Architecture

This document describes how **MarkDiff** is structured internally and why key design choices were made.

## System Overview

```mermaid
flowchart TB
  subgraph Browser["Browser UI (Zero-Build Vanilla ES Modules)"]
    MB["Sticky Menubar<br/>(New, Open, Save As, Delete, Commit, Revert,<br/>View, Sync, Theme, PDF, LaTeX, Templates, ∑ Help, Settings)"]
    ED["Draft Panel<br/>(Pinned [0] Metadata + Titled Blocks + LaTeX Autocomplete)"]
    PR["Live Output Panel<br/>(KaTeX + Marked + Highlight.js + 4-Color Diff)"]
    SS["scroll_sync.js<br/>(getBoundingClientRect Block-Anchor Sync)"]
    ED <--> SS
    PR <--> SS
  end

  subgraph Backend["FastAPI Server (backend/)"]
    APP["app.py<br/>(REST API, middleware, static serving)"]
    PM["projects.py<br/>(Project-per-folder manager)"]
    ST["storage.py<br/>(.md + .markdiff/*.json + figures/ + templates/)"]
    GO["git_ops.py<br/>(Isolated git CLI wrapper)"]
    DE["diff_engine.py<br/>(Atomic token 4-state diff)"]
    LX["latex_export.py<br/>(Markdown → .tex + local pdflatex)"]
    SET["settings.py<br/>(.markdiff-settings.json)"]
    LOG["logging_config.py<br/>(Console + rotating logs/markdiff.log)"]
  end

  subgraph Disk["Local Filesystem (100% Offline)"]
    WS["papers/&lt;slug&gt;/<br/>(.git/, &lt;slug&gt;.md, .markdiff/, figures/, templates/)"]
    CFG[".markdiff-settings.json"]
    LF["logs/markdiff.log"]
    VN["frontend/vendor/<br/>(KaTeX + fonts, Marked, Highlight.js)"]
  end

  Browser -->|REST /api/...| APP
  APP --> PM --> ST
  PM --> GO
  APP --> DE
  APP --> LX
  APP --> SET --> CFG
  APP --> LOG --> LF
  ST <--> WS
  GO <--> WS
  Browser -->|offline static| VN
```

## Module Map

### Backend (`backend/`)

| Module | Responsibility |
| --- | --- |
| `app.py` | FastAPI app factory (`create_app`), request-logging & `Cache-Control: no-store` middleware, global `422`/`500` JSON exception handlers, chunked upload size enforcement (`25 MB` figures, `5 MB` templates), sample tutorial seeding, and static file mounting. |
| `models.py` | Pydantic schemas for blocks, metadata, documents, projects, commits, diff spans, settings, logs, and exports. |
| `projects.py` | `ProjectManager` managing isolated `<workspace>/<slug>/` directories (each with its own `.git/`, single `.md` file, `.markdiff/<slug>.json`, `figures/`, and `templates/`). |
| `storage.py` | Lossless plain `.md` + sidecar JSON manifest persistence, figure/template filename sanitization, and directory auto-creation. |
| `git_ops.py` | Thin `git` CLI wrapper operating strictly inside each paper's `.git` directory (`commit`, `log`, `show`, `revert`, `current_branch`, `set_author`), with `FileNotFoundError` and `30s` timeout guards. |
| `diff_engine.py` | Token-level diff using `difflib.SequenceMatcher` with atomic tokens for fenced code blocks, display math (`$$...$$`), and inline math (`$...$`). Emits `legacy`, `add`, `delete`, and `edit` (adjacent delete+insert replacement). |
| `latex_export.py` | Deterministic Markdown → `.tex` converter (`Default (Standard Article)` + global `.cls`/`.sty`/`.bst` templates, `Custom Preamble`, `booktabs`, `url`, `hyperref[hidelinks]`, multi-block `\begin{abstract}`, multi-author deduplicated superscripts with IJCAI `\affiliations`/`\emails` + universal fallback, GFM tables → `\begin{tabular}` with `xcolor` extreme-value spans, `@key` → `\cite{key}` + `\begin{thebibliography}` or `\bibliographystyle` + `\bibliography{references}`), and local `pdflatex` (or `pdflatex → bibtex → pdflatex → pdflatex`) compilation with `60s`/`30s` timeouts. |
| `templates_registry.py` | Global LaTeX template registry stored under `<workspace>/templates/` + `registry.json` (`name`, `type` = `main` \| `bib`, `options`, `preamble`), auto-discovery, editing, and pruning. |
| `bib.py` | Brace-aware BibTeX parser, `@key` extractor/replacer (skips emails, code, and math), and built-in `\begin{thebibliography}` generator. |
| `table_import.py` | Parses uploaded `.csv`, `.tsv`, `.txt` (stdlib `csv` + delimiter auto-detect) and `.xlsx` (`openpyxl` read-only, multi-sheet) into normalized rows for the Table Import Modal. |
| `settings.py` | JSON persistence for `AppSettings` in gitignored `.markdiff-settings.json`. |
| `logging_config.py` | Configures the `markdiff` logger with console + rotating file (`logs/markdiff.log`, 5 MB × 3 backups), runtime level updates, and safe tail reading. |

### Frontend (`frontend/`)

| File | Responsibility |
| --- | --- |
| `index.html` | Sticky top menubar, diff legend/baseline strip, 2-panel workspace, and generic modal overlay. |
| `css/styles.css` | Light & dark theme CSS tokens, responsive `R/L ↔ U/D` layouts, 4-color diff styling, metadata hero, cheat-sheet grid, log viewer, and error detail box. |
| `js/api.js` | Fetch API client targeting either `/api/projects/{id}/...` or legacy `/api/files/{filename}/...`. |
| `js/app.js` | UI state controller, collapsible pinned `[0]` multi-author metadata card (auto-sizing affiliations/emails), auto-sizing collapsible block editor, project Rename/Delete in `Open`, Global Templates CRUD modal, Settings, live System Status pill & modal, `Error Details` modal, `beforeunload` guard, and global error hooks. |
| `js/diff_render.js` | Renders Markdown (`marked`), math (`KaTeX`), code (`highlight.js`), styled `<figure>`/`<figcaption>` captions (with inline KaTeX math), multi-author centered hero, and 4-color diff spans — keeping math placeholders plain inside `<img>` attributes. |
| `js/scroll_sync.js` | Block-anchor proportional scroll synchronization using `getBoundingClientRect()` relative to each scroll container with feedback-loop locking and top/bottom edge snapping. |
| `js/latex_helper.js` | Offline LaTeX autocomplete (`\` strictly inside `$...$` / `$$...$$` with live KaTeX previews) and searchable `∑ Help` cheat-sheet modal. |
| `js/notifications.js` | Notification Center: menubar Bell icon + unread badge, popover history drawer (**All** / **Errors** / **Clear**), and bottom-right corner toast stack. |
| `js/citations.js` | Client-side BibTeX parser, live `(Author, Year)` citation pills, and WhatsApp-style `@key` autocomplete. |
| `js/block_slice.js` | Pure lossless block slicing (`Split`, `Slice`, `Merge↑`) preserving code fences, display math, and headings. |
| `js/undo_redo.js` | Bounded snapshot Undo/Redo stack (`maxDepth: 50`) for structural actions and grouped edits. |
| `js/icons.js` | Lightweight, 100% offline Lucide-style inline SVG icon set. |
| `js/paste_helpers.js` | Clipboard TSV/CSV → Markdown table converter and pasted/dropped image extractor. |
| `js/table_import.js` | Interactive Table Import Modal (`.csv`/`.tsv`/`.txt`/`.xlsx`) with live Markdown / LaTeX preview. |
| `vendor/` | Locally bundled offline assets (KaTeX + fonts, Marked, Highlight.js). Zero CDN requests. |

## Sidecar Manifest Format

Plain `.md` files contain **zero** MarkDiff markers or frontmatter. Structural metadata lives in `.markdiff/<stem>.json`:

```json
{
  "version": 1,
  "file": "neurips_2026.md",
  "separator": "\n\n",
  "metadata": {
    "title": "Adaptive Policy Bounds",
    "author": "Hamza Ba-mohammed",
    "email": "hamza.bamohammed@um6p.ma",
    "date": "December 2026"
  },
  "blocks": [
    {
      "id": "a1b2c3d4",
      "title": "Abstract: Problem & Contribution",
      "char_length": 182,
      "line_count": 3
    }
  ]
}
```

On load, `storage.py` slices by exact `char_length` offsets when the file matches, and falls back to `line_count` slicing if the `.md` file was edited externally.
