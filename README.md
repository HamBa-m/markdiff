# MarkDiff

Lightweight, offline web application for drafting research papers in Markdown with visual 4-color diff tracking, Jupyter-style titled blocks, local Git versioning, scientific notation rendering, figure imports, LaTeX export, and local `pdflatex` PDF compilation.

## Architecture Decisions
- **Backend:** Python FastAPI local server (`backend/`) + browser UI (`frontend/`)
- **Block Format:** Plain, untouched `.md` files with sidecar JSON manifests in `papers/.markdiff/<name>.json`
- **Diff Semantics:** Adjacent delete+insert replacement rendered as **blue** (`edit`), standalone inserts in **green** (`add`), standalone deletes in **red** (`delete`), unchanged text in **black** (`legacy`). Math (`$...$`, `$$...$$`) and fenced code blocks are tokenized atomically.
- **2-Panel Layout:** Block Editor | Live Rendered Diff Preview (toggleable Right/Left ↔ Up/Down) with block-anchor synchronized scrolling.
- **Versioning:** Isolated Git repository inside `papers/` so paper commits and reverts never interfere with MarkDiff's source code repository.
- **Figures & Export:** Figures saved separately under `papers/figures/` with relative paths; built-in Markdown → `.tex` converter; PDF compiled via local `pdflatex`.
- **Offline Assets:** KaTeX (+ fonts), Marked, and Highlight.js are vendored locally under `frontend/vendor/`.

## Run Locally

```bash
pip install -r requirements-dev.txt
uvicorn backend.app:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

## Development Checks

```bash
black backend tests
pytest -v
```
