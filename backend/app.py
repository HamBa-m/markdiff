"""FastAPI application entry point for MarkDiff."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.diff_engine import diff_documents
from backend.git_ops import GitError, WorkspaceGit
from backend.latex_export import (
    LATEX_PRESETS,
    LatexCompileError,
    blocks_to_latex,
    compile_latex_to_pdf,
    find_pdflatex,
    list_latex_presets,
)
from backend.table_import import parse_table_bytes
from backend.logging_config import (
    configure_logging,
    normalize_log_level,
    read_log_tail,
    set_log_level,
)
from backend.models import (
    AppSettings,
    Block,
    CommitInfo,
    CommitRequest,
    CreateDocumentRequest,
    CreateProjectRequest,
    Document,
    DocumentDiffResponse,
    ExportLatexRequest,
    ExportLatexResponse,
    FigureUploadResponse,
    LatexPresetInfo,
    LogsResponse,
    ProjectInfo,
    RenameProjectRequest,
    RevertRequest,
    SaveDocumentRequest,
    SettingsResponse,
    TemplateEntry,
    TemplateUpdateRequest,
    TemplateUploadResponse,
)
from backend.projects import ProjectManager
from backend.settings import SettingsStore
from backend.storage import PaperStorage, normalize_md_filename
from backend.templates_registry import TemplateRegistry

logger = logging.getLogger("markdiff.app")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DEFAULT_WORKSPACE = Path(os.environ.get("MARKDIFF_WORKSPACE", BASE_DIR / "papers"))
MAX_FIGURE_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_TABLE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_TEMPLATE_BYTES = 5 * 1024 * 1024  # 5 MB
UPLOAD_CHUNK_BYTES = 1024 * 1024  # 1 MB


async def _read_upload_bounded(upload: UploadFile, max_bytes: int, label: str) -> bytes:
    """Read an upload stream in chunks and reject oversized payloads with HTTP 413."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            logger.warning(
                "rejected oversized %s upload '%s' (> %d MB)",
                label,
                upload.filename,
                limit_mb,
            )
            raise HTTPException(
                status_code=413,
                detail=f"{label.capitalize()} exceeds the {limit_mb} MB size limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _seed_sample_paper(storage: PaperStorage, git: WorkspaceGit) -> None:
    """Create a sample research paper draft on first run so the UI starts populated."""
    if storage.list_documents():
        return

    sample_blocks = [
        Block(
            id="tut00001",
            title="Welcome: How MarkDiff Works",
            content=(
                "# MarkDiff Quick-Start & Typing Guide\n\n"
                "Welcome to **MarkDiff** — an offline drafting workspace for research "
                "papers with visual diff tracking and local Git versioning.\n\n"
                "- Each card on the left is a **titled block** representing one core idea.\n"
                "- Use **+ Add Block**, **↑ / ↓** to reorder, **Split** (`Ctrl+Shift+Enter`) "
                "to cut at the cursor, **Slice** to split on blank lines, **Merge↑** to "
                "recombine, and **×** to remove blocks.\n"
                "- Press **`Ctrl+Z` / `Ctrl+Y`** (or **↶ / ↷**) to undo/redo both "
                "structural actions and typing edits.\n"
                "- Your `.md` file stays completely clean; block titles live in "
                "`.markdiff/<name>.json` and are never printed in the PDF."
            ),
        ),
        Block(
            id="tut00002",
            title="Markdown Formatting Rules",
            content=(
                "## Markdown Essentials\n\n"
                "Use standard Markdown syntax for prose structure:\n\n"
                "- **Bold** with `**text**`, *italic* with `*text*`, and "
                "`inline code` with backticks.\n"
                "- Headings use `#` (Section), `##` (Subsection), and `###` (Subsubsection).\n"
                "- Numbered lists work naturally:\n\n"
                "1. Draft ideas block by block.\n"
                "2. Review color-coded diffs in the right panel.\n"
                "3. Commit milestones before major rewrites.\n\n"
                "> Tip: Blockquotes start with `>` and export cleanly to LaTeX."
            ),
        ),
        Block(
            id="tut00003",
            title="LaTeX Math & Code Snippets",
            content=(
                "## Scientific Notation & Code\n\n"
                "Wrap inline math in single dollars like "
                "$O(\\sqrt{T \\log T})$, or display equations in double dollars. "
                "Type `\\` inside `$...$` / `$$...$$` for live LaTeX autocomplete, "
                "or click **∑ Help** in the menubar for the searchable cheat-sheet.\n\n"
                "$$\n"
                "J(\\theta) = \\mathbb{E}_{\\tau \\sim \\pi_\\theta}"
                "\\left[ \\sum_{t=0}^{H} \\gamma^t r_t(s_t, a_t) \\right]\n"
                "$$\n\n"
                "Fenced code blocks are syntax-highlighted and kept atomic during diffs:\n\n"
                "```python\n"
                "def policy_update(params, grad, lr=1e-3, clip=0.2):\n"
                "    norm = (grad ** 2).sum() ** 0.5\n"
                "    scale = min(1.0, clip / (norm + 1e-8))\n"
                "    return params + lr * scale * grad\n"
                "```"
            ),
        ),
        Block(
            id="tut00004",
            title="4-Color Diff & Git Versioning",
            content=(
                "## Tracking Changes & Versions\n\n"
                "Try editing a word in this block to see live change tracking against "
                "your latest Git commit:\n\n"
                "- **Legacy (black/light):** unchanged text.\n"
                "- **Added (green):** newly inserted words or blocks.\n"
                "- **Edited (blue):** replaced text (hover to inspect previous text).\n"
                "- **Deleted (red):** removed text or deleted blocks.\n\n"
                "Use **Commit** to save a version, **Diff vs** to pick any baseline "
                "commit, and **Revert** to restore an older snapshot."
            ),
        ),
        Block(
            id="tut00005",
            title="Figures, Tables, References & Export",
            content=(
                "## Figures, Tables, References & Export\n\n"
                "- **Figures:** Click **Fig**, paste a screenshot (`Ctrl+V`), or "
                "drag-and-drop an image onto any block (`figures/`).\n"
                "- **Tables:** Drag-and-drop a `.csv`, `.tsv`, `.txt`, or `.xlsx` file "
                "(or click **Tbl**) to open the **Table Import Modal** with separator, "
                "sheet, header, bold-first-column, decimal rounding, **max/min row or "
                "column highlighting** (bold or blue/red), caption, and Markdown vs "
                "LaTeX preview. Pasting TSV/CSV cells also converts directly.\n"
                "- **References (`[R]`):** Add BibTeX entries in the pinned **`[R]`** "
                "card at the bottom (`references.bib`). Type `@` in prose for "
                "autocomplete and live `(Author, Year)` pills — exports cleanly via "
                "built-in `\\begin{thebibliography}`.\n"
                "- **Templates:** Click **Templates** in the menubar to drag-and-drop "
                "official `.sty`, `.cls`, or `.bst` venue files into `templates/`.\n"
                "- **LaTeX / PDF:** Choose a preset in **Settings** (`article`, "
                "`NeurIPS`, `ICLR`, `ICML`, `IJCAI`, `AAAI`, `ECAI`, `AAMAS`, `ACM`, "
                "`IEEE`), then export a `.tex` script (**LaTeX**) or compile a PDF "
                "with local `pdflatex` (**PDF**)."
            ),
        ),
        Block(
            id="tut00006",
            title="Draft Repos, Layout & Shortcuts",
            content=(
                "## Workspace & UI Tips\n\n"
                "- **New** creates an isolated draft repository (`papers/<slug>/`) with "
                "its own `.git/`, single `.md` file, `figures/`, and `templates/`.\n"
                "- **Open** switches between draft repositories and legacy flat drafts.\n"
                "- Toggle **View: R/L** (side-by-side vs stacked), **Sync: ON/OFF**, "
                "**Dark / Light**, and per-panel **A- / A+** font controls.\n"
                "- Press `Ctrl+S` to save, `Ctrl+Z` / `Ctrl+Y` to undo/redo, "
                "`Ctrl+Shift+Enter` to split a block at cursor, and click the "
                "**Bell** icon to inspect notifications and logs."
            ),
        ),
    ]
    filename = storage.save_document("sample_paper.md", sample_blocks)
    git.commit_paths(
        [filename, storage.relative_manifest_path(filename)],
        "Add MarkDiff tutorial and typing guide",
    )


def create_app(
    workspace_dir: Path | None = None,
    settings_path: Path | None = None,
    log_dir: Path | None = None,
) -> FastAPI:
    """Create and configure the MarkDiff FastAPI application."""
    app = FastAPI(title="MarkDiff", version="0.2.0")

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request, exc: RequestValidationError):
        parts = []
        for err in exc.errors()[:5]:
            loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
            msg = err.get("msg", "Invalid value")
            parts.append(f"{loc}: {msg}" if loc else msg)
        detail = "Invalid request — " + "; ".join(parts)
        logger.warning(
            "validation error on %s %s: %s", request.method, request.url.path, detail
        )
        return JSONResponse(
            status_code=422,
            content={"detail": detail, "code": "validation_error"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request, exc: Exception):
        logger.exception(
            "unhandled server exception on %s %s", request.method, request.url.path
        )
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error. Check Application Logs for details.",
                "code": "internal_error",
            },
        )

    settings_store = SettingsStore(settings_path)
    env_workspace = os.environ.get("MARKDIFF_WORKSPACE")
    saved_settings = settings_store.load(default_workspace=str(DEFAULT_WORKSPACE))
    log_file = configure_logging(level=saved_settings.log_level, log_dir=log_dir)

    @app.middleware("http")
    async def request_logging_and_no_cache(request, call_next):
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "unhandled error on %s %s", request.method, request.url.path
            )
            raise
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        elapsed_ms = (time.perf_counter() - start) * 1000
        # Skip noisy successful static asset hits; always log API calls and errors.
        is_static = request.url.path.startswith("/static/")
        if not is_static or response.status_code >= 400:
            lvl = logging.WARNING if response.status_code >= 400 else logging.INFO
            logger.log(
                lvl,
                "%s %s -> %d (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
            )
        return response

    if workspace_dir is not None:
        ws = workspace_dir.resolve()
    elif env_workspace:
        ws = Path(env_workspace).resolve()
    else:
        ws = Path(saved_settings.workspace_dir or DEFAULT_WORKSPACE).resolve()

    logger.info(
        "MarkDiff started (workspace=%s, log_file=%s, level=%s)",
        ws,
        log_file,
        normalize_log_level(saved_settings.log_level),
    )

    storage = PaperStorage(ws)
    git = WorkspaceGit(ws)
    projects = ProjectManager(ws)
    template_registry = TemplateRegistry(storage.templates_dir)
    git.ensure_repo()
    if saved_settings.git_author_name or saved_settings.git_author_email:
        git.set_author(saved_settings.git_author_name, saved_settings.git_author_email)
    if workspace_dir is None:
        _seed_sample_paper(storage, git)

    def _current_settings() -> AppSettings:
        return settings_store.load(default_workspace=str(ws))

    def _resolve_active_templates(
        cur: AppSettings,
    ) -> tuple[dict | None, dict | None]:
        main_tpl = None
        if cur.latex_preset and cur.latex_preset != "article":
            cand = template_registry.get_template(cur.latex_preset)
            if cand and cand["type"] == "main":
                main_tpl = cand
        bib_tpl = None
        if cur.bib_style and cur.bib_style != "builtin":
            cand = template_registry.get_template(cur.bib_style)
            if cand and cand["type"] == "bib":
                bib_tpl = cand
        return main_tpl, bib_tpl

    def _doc_paths(filename: str) -> list[str]:
        safe = normalize_md_filename(filename)
        return [safe, storage.relative_manifest_path(safe)]

    started_at = time.monotonic()

    def _probe_tool(executable: str | None) -> dict[str, object]:
        if not executable:
            return {"available": False, "path": None, "version": None}
        version_line: str | None = None
        try:
            proc = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3,
            )
            out = (proc.stdout or proc.stderr or "").strip()
            if out:
                version_line = out.splitlines()[0][:140]
        except Exception:
            version_line = None
        return {"available": True, "path": executable, "version": version_line}

    @app.get("/api/health")
    def health() -> dict[str, object]:
        cur = _current_settings()
        pdflatex_bin = find_pdflatex(cur.pdflatex_path)
        bibtex_bin = shutil.which("bibtex")
        git_bin = shutil.which("git")
        main_tpl, bib_tpl = _resolve_active_templates(cur)
        return {
            "status": "ok",
            "workspace": str(ws),
            "uptime_seconds": round(time.monotonic() - started_at, 1),
            "pdflatex_available": pdflatex_bin is not None,
            "pdflatex": _probe_tool(pdflatex_bin),
            "bibtex": _probe_tool(bibtex_bin),
            "git": _probe_tool(git_bin),
            "active_template": (
                main_tpl["name"] if main_tpl else "Default (Standard Article)"
            ),
            "active_bib_style": (
                bib_tpl["name"] if bib_tpl else "Built-in (thebibliography)"
            ),
            "git_head": git.head_commit(),
        }

    @app.get("/api/settings", response_model=SettingsResponse)
    def get_settings() -> SettingsResponse:
        cur = _current_settings()
        configured = Path(cur.workspace_dir).resolve() if cur.workspace_dir else ws
        return SettingsResponse(
            settings=cur,
            effective_workspace=str(ws),
            detected_pdflatex=find_pdflatex(cur.pdflatex_path),
            latex_presets=[LatexPresetInfo(**p) for p in list_latex_presets()],
            templates=[TemplateEntry(**t) for t in template_registry.list_templates()],
            restart_required=configured != ws,
        )

    @app.put("/api/settings", response_model=SettingsResponse)
    def update_settings(payload: AppSettings) -> SettingsResponse:
        cleaned_ws = payload.workspace_dir.strip() or str(ws)
        target_ws = Path(cleaned_ws).expanduser().resolve()
        try:
            target_ws.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot access workspace directory '{target_ws}': {exc}",
            ) from exc

        preset_id = payload.latex_preset.strip() or "article"
        if preset_id != "article":
            cand = template_registry.get_template(preset_id)
            if not cand or cand["type"] != "main":
                preset_id = "article"

        bib_id = payload.bib_style.strip() or "builtin"
        if bib_id != "builtin":
            cand = template_registry.get_template(bib_id)
            if not cand or cand["type"] != "bib":
                bib_id = "builtin"

        normalized_level = normalize_log_level(payload.log_level)
        updated = payload.model_copy(
            update={
                "workspace_dir": str(target_ws),
                "default_author": payload.default_author.strip() or "Author",
                "git_author_name": payload.git_author_name.strip(),
                "git_author_email": payload.git_author_email.strip(),
                "pdflatex_path": payload.pdflatex_path.strip(),
                "latex_preset": preset_id,
                "bib_style": bib_id,
                "log_level": normalized_level,
            }
        )
        settings_store.save(updated)
        set_log_level(normalized_level)
        logger.info(
            "settings updated (preset=%s, log_level=%s)", preset_id, normalized_level
        )
        if updated.git_author_name or updated.git_author_email:
            git.set_author(updated.git_author_name, updated.git_author_email)

        return SettingsResponse(
            settings=updated,
            effective_workspace=str(ws),
            detected_pdflatex=find_pdflatex(updated.pdflatex_path),
            latex_presets=[LatexPresetInfo(**p) for p in list_latex_presets()],
            restart_required=target_ws != ws,
        )

    @app.get("/api/logs", response_model=LogsResponse)
    def get_logs(tail: int = Query(default=200, ge=1, le=2000)) -> LogsResponse:
        cur = _current_settings()
        return LogsResponse(
            log_file=str(log_file),
            level=normalize_log_level(cur.log_level),
            lines=read_log_tail(log_file, tail=tail),
        )

    @app.get("/api/files", response_model=list[str])
    def list_files() -> list[str]:
        return storage.list_documents()

    # ---- Project-per-folder draft repositories (Option A: 1 .md per repo) ----

    def _resolve_project(
        project_id: str,
    ) -> tuple[Path, PaperStorage, WorkspaceGit, str]:
        try:
            return projects.resolve(project_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/projects", response_model=list[ProjectInfo])
    def list_projects() -> list[ProjectInfo]:
        return projects.list_projects()

    @app.post("/api/projects", response_model=Document, status_code=201)
    def create_project(payload: CreateProjectRequest) -> Document:
        cur = _current_settings()
        try:
            slug, _, p_storage, p_git, md_name, blocks = projects.create_project(
                payload.name,
                title=payload.title,
                initial_content=payload.initial_content,
                git_author_name=cur.git_author_name,
                git_author_email=cur.git_author_email,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        return Document(
            filename=md_name,
            blocks=blocks,
            dirty=p_git.is_file_dirty(paths),
            head_commit=p_git.head_commit(),
            project_id=slug,
            branch=p_git.current_branch(),
        )

    @app.get("/api/projects/{project_id}", response_model=Document)
    def get_project(project_id: str) -> Document:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        blocks, meta = p_storage.load_document_with_metadata(md_name)
        refs = p_storage.load_references(md_name)
        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        return Document(
            filename=md_name,
            blocks=blocks,
            metadata=meta,
            references_bib=refs,
            dirty=p_git.is_file_dirty(paths),
            head_commit=p_git.head_commit(),
            project_id=project_id,
            branch=p_git.current_branch(),
        )

    @app.put("/api/projects/{project_id}", response_model=Document)
    def save_project(project_id: str, payload: SaveDocumentRequest) -> Document:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        _, existing_meta = p_storage.load_document_with_metadata(md_name)
        meta = payload.metadata if payload.metadata is not None else existing_meta
        p_storage.save_document(md_name, payload.blocks, meta)
        if payload.references_bib is not None:
            p_storage.save_references(payload.references_bib)
        refs = p_storage.load_references(md_name)
        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        return Document(
            filename=md_name,
            blocks=payload.blocks,
            metadata=meta,
            references_bib=refs,
            dirty=p_git.is_file_dirty(paths),
            head_commit=p_git.head_commit(),
            project_id=project_id,
            branch=p_git.current_branch(),
        )

    @app.patch("/api/projects/{project_id}", response_model=ProjectInfo)
    def rename_project(project_id: str, payload: RenameProjectRequest) -> ProjectInfo:
        try:
            return projects.rename_project(project_id, payload.name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> dict[str, str]:
        try:
            projects.delete_project(project_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"deleted": project_id}

    @app.get("/api/projects/{project_id}/history", response_model=list[CommitInfo])
    def get_project_history(project_id: str) -> list[CommitInfo]:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        return p_git.log(paths=[md_name, p_storage.relative_manifest_path(md_name)])

    @app.post("/api/projects/{project_id}/commit", response_model=CommitInfo)
    def commit_project(project_id: str, payload: CommitRequest) -> CommitInfo:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        if payload.blocks is not None:
            _, existing_meta = p_storage.load_document_with_metadata(md_name)
            meta = payload.metadata if payload.metadata is not None else existing_meta
            p_storage.save_document(md_name, payload.blocks, meta)
        if payload.references_bib is not None:
            p_storage.save_references(payload.references_bib)
        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        if p_storage.references_path().is_file():
            paths.append("references.bib")
        if p_storage.figures_dir.is_dir() and any(p_storage.figures_dir.iterdir()):
            paths.append("figures")
        if p_storage.templates_dir.is_dir() and any(p_storage.templates_dir.iterdir()):
            paths.append("templates")
        try:
            return p_git.commit_paths(paths, payload.message)
        except GitError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/projects/{project_id}/revert", response_model=Document)
    def revert_project(project_id: str, payload: RevertRequest) -> Document:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        try:
            p_git.revert_paths_to_commit(payload.commit_hash, paths)
            blocks, meta = p_storage.load_document_with_metadata(md_name)
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Document(
            filename=md_name,
            blocks=blocks,
            metadata=meta,
            references_bib=p_storage.load_references(md_name),
            dirty=p_git.is_file_dirty(paths),
            head_commit=p_git.head_commit(),
            project_id=project_id,
            branch=p_git.current_branch(),
        )

    @app.get("/api/projects/{project_id}/diff", response_model=DocumentDiffResponse)
    def get_project_diff(
        project_id: str, baseline: str | None = Query(default=None)
    ) -> DocumentDiffResponse:
        _, p_storage, p_git, md_name = _resolve_project(project_id)
        working_blocks = p_storage.load_document(md_name)
        paths = [md_name, p_storage.relative_manifest_path(md_name)]
        history = p_git.log(paths=paths)
        chosen_commit: CommitInfo | None = None
        if baseline:
            for item in history:
                if item.hash.startswith(baseline) or item.short_hash == baseline:
                    chosen_commit = item
                    break
            target_ref = chosen_commit.hash if chosen_commit else baseline
        elif history:
            chosen_commit = history[0]
            target_ref = chosen_commit.hash
        else:
            target_ref = None

        baseline_blocks: list[Block] = []
        if target_ref:
            base_md = p_git.show_file(target_ref, md_name)
            base_mf = p_git.show_file(
                target_ref, p_storage.relative_manifest_path(md_name)
            )
            if base_md is not None:
                baseline_blocks = p_storage.parse_markdown_with_manifest(
                    base_md, base_mf
                )

        block_diffs, summary = diff_documents(baseline_blocks, working_blocks)
        return DocumentDiffResponse(
            filename=md_name,
            baseline_commit=chosen_commit.short_hash if chosen_commit else target_ref,
            baseline_message=chosen_commit.message if chosen_commit else None,
            blocks=block_diffs,
            summary=summary,
        )

    @app.post(
        "/api/projects/{project_id}/figures",
        response_model=FigureUploadResponse,
        status_code=201,
    )
    async def upload_project_figure(
        project_id: str, file: UploadFile = File(...)
    ) -> FigureUploadResponse:
        _, p_storage, _, _ = _resolve_project(project_id)
        data = await _read_upload_bounded(file, MAX_FIGURE_BYTES, "figure")
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded figure is empty.")
        try:
            saved_name, rel_path = p_storage.save_figure(
                file.filename or "fig.png", data
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        caption = Path(saved_name).stem.replace("_", " ").replace("-", " ").title()
        return FigureUploadResponse(
            filename=saved_name,
            relative_path=rel_path,
            markdown_snippet=f"![{caption}]({rel_path})",
        )

    @app.get("/api/projects/{project_id}/templates", response_model=list[str])
    def list_project_templates(project_id: str) -> list[str]:
        _, p_storage, _, _ = _resolve_project(project_id)
        return p_storage.list_templates()

    @app.post(
        "/api/projects/{project_id}/templates",
        response_model=TemplateUploadResponse,
        status_code=201,
    )
    async def upload_project_template(
        project_id: str, file: UploadFile = File(...)
    ) -> TemplateUploadResponse:
        _, p_storage, _, _ = _resolve_project(project_id)
        data = await _read_upload_bounded(file, MAX_TEMPLATE_BYTES, "template")
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded template is empty.")
        try:
            saved_name, rel_path = p_storage.save_template(file.filename or "", data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return TemplateUploadResponse(filename=saved_name, relative_path=rel_path)

    @app.delete("/api/projects/{project_id}/templates/{filename}")
    def delete_project_template(project_id: str, filename: str) -> dict[str, str]:
        _, p_storage, _, _ = _resolve_project(project_id)
        try:
            p_storage.delete_template(filename)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"deleted": filename}

    @app.post(
        "/api/projects/{project_id}/export/latex",
        response_model=ExportLatexResponse,
    )
    def export_project_latex(
        project_id: str, payload: ExportLatexRequest
    ) -> ExportLatexResponse:
        project_dir, p_storage, _, md_name = _resolve_project(project_id)
        disk_blocks, meta = p_storage.load_document_with_metadata(md_name)
        blocks = payload.blocks if payload.blocks is not None else disk_blocks
        cur = _current_settings()
        doc_title = (
            payload.title or meta.title.strip() or project_id.replace("_", " ").title()
        )
        doc_author = (
            payload.author or meta.author.strip() or cur.default_author or "Author"
        )
        doc_email = payload.email if payload.email is not None else meta.email
        doc_date = payload.date if payload.date is not None else meta.date
        doc_authors = payload.authors if payload.authors is not None else meta.authors
        doc_refs = (
            payload.references_bib
            if payload.references_bib is not None
            else p_storage.load_references(md_name)
        )
        main_tpl, bib_tpl = _resolve_active_templates(cur)
        tex_source = blocks_to_latex(
            blocks,
            title=doc_title,
            author=doc_author,
            email=doc_email,
            date=doc_date,
            authors=doc_authors,
            references_bib=doc_refs,
            preset=cur.latex_preset,
            workspace_dir=project_dir,
            main_template=main_tpl,
            bib_template=bib_tpl,
        )
        return ExportLatexResponse(
            filename=f"{Path(md_name).stem}.tex",
            tex_source=tex_source,
        )

    @app.post("/api/projects/{project_id}/export/pdf")
    def export_project_pdf(project_id: str, payload: ExportLatexRequest) -> Response:
        project_dir, p_storage, _, md_name = _resolve_project(project_id)
        disk_blocks, meta = p_storage.load_document_with_metadata(md_name)
        blocks = payload.blocks if payload.blocks is not None else disk_blocks
        cur = _current_settings()
        doc_title = (
            payload.title or meta.title.strip() or project_id.replace("_", " ").title()
        )
        doc_author = (
            payload.author or meta.author.strip() or cur.default_author or "Author"
        )
        doc_email = payload.email if payload.email is not None else meta.email
        doc_date = payload.date if payload.date is not None else meta.date
        doc_authors = payload.authors if payload.authors is not None else meta.authors
        doc_refs = (
            payload.references_bib
            if payload.references_bib is not None
            else p_storage.load_references(md_name)
        )
        main_tpl, bib_tpl = _resolve_active_templates(cur)
        use_bibtex = bool(bib_tpl and doc_refs.strip())
        tex_source = blocks_to_latex(
            blocks,
            title=doc_title,
            author=doc_author,
            email=doc_email,
            date=doc_date,
            authors=doc_authors,
            references_bib=doc_refs,
            preset=cur.latex_preset,
            workspace_dir=project_dir,
            main_template=main_tpl,
            bib_template=bib_tpl,
        )
        try:
            pdf_bytes = compile_latex_to_pdf(
                tex_source,
                project_dir,
                pdflatex_override=cur.pdflatex_path,
                global_templates_dir=template_registry.templates_dir,
                references_bib=doc_refs,
                use_bibtex=use_bibtex,
            )
        except LatexCompileError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        pdf_name = f"{Path(md_name).stem}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{pdf_name}"'},
        )

    @app.get("/project-figures/{project_id}/{filename}")
    def serve_project_figure(project_id: str, filename: str) -> FileResponse:
        _, p_storage, _, _ = _resolve_project(project_id)
        fig_path = (p_storage.figures_dir / Path(filename).name).resolve()
        if fig_path.parent != p_storage.figures_dir or not fig_path.is_file():
            raise HTTPException(status_code=404, detail="Figure not found.")
        return FileResponse(fig_path)

    @app.post("/api/files", response_model=Document, status_code=201)
    def create_file(payload: CreateDocumentRequest) -> Document:
        try:
            safe = normalize_md_filename(payload.filename)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if storage.exists(safe):
            raise HTTPException(
                status_code=409, detail=f"Document '{safe}' already exists."
            )
        blocks = [
            Block(
                id=uuid.uuid4().hex[:8],
                title=payload.title.strip() or "Introduction",
                content=payload.initial_content,
            )
        ]
        storage.save_document(safe, blocks)
        return Document(
            filename=safe,
            blocks=blocks,
            dirty=git.is_file_dirty(_doc_paths(safe)),
            head_commit=git.head_commit(),
        )

    @app.get("/api/files/{filename}", response_model=Document)
    def get_file(filename: str) -> Document:
        try:
            safe = normalize_md_filename(filename)
            blocks, meta = storage.load_document_with_metadata(safe)
            refs = storage.load_references(safe)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Document(
            filename=safe,
            blocks=blocks,
            metadata=meta,
            references_bib=refs,
            dirty=git.is_file_dirty(_doc_paths(safe)),
            head_commit=git.head_commit(),
        )

    @app.put("/api/files/{filename}", response_model=Document)
    def save_file(filename: str, payload: SaveDocumentRequest) -> Document:
        try:
            target = (
                normalize_md_filename(payload.new_filename)
                if payload.new_filename
                else normalize_md_filename(filename)
            )
            existing_meta = None
            if storage.exists(target):
                _, existing_meta = storage.load_document_with_metadata(target)
            elif storage.exists(normalize_md_filename(filename)):
                _, existing_meta = storage.load_document_with_metadata(
                    normalize_md_filename(filename)
                )
            meta = payload.metadata if payload.metadata is not None else existing_meta
            storage.save_document(target, payload.blocks, meta)
            if payload.references_bib is not None:
                storage.save_references(payload.references_bib)
            refs = storage.load_references(target)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Document(
            filename=target,
            blocks=payload.blocks,
            metadata=meta or storage.parse_metadata(None),
            references_bib=refs,
            dirty=git.is_file_dirty(_doc_paths(target)),
            head_commit=git.head_commit(),
        )

    @app.delete("/api/files/{filename}")
    def delete_file(filename: str) -> dict[str, str]:
        try:
            safe = normalize_md_filename(filename)
            storage.delete_document(safe)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"deleted": safe}

    @app.get("/api/files/{filename}/history", response_model=list[CommitInfo])
    def get_history(filename: str) -> list[CommitInfo]:
        try:
            paths = _doc_paths(filename)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return git.log(paths=paths)

    @app.post("/api/files/{filename}/commit", response_model=CommitInfo)
    def commit_file(filename: str, payload: CommitRequest) -> CommitInfo:
        try:
            safe = normalize_md_filename(filename)
            if payload.blocks is not None:
                existing_meta = None
                if storage.exists(safe):
                    _, existing_meta = storage.load_document_with_metadata(safe)
                meta = (
                    payload.metadata if payload.metadata is not None else existing_meta
                )
                storage.save_document(safe, payload.blocks, meta)
            elif not storage.exists(safe):
                raise FileNotFoundError(f"Document '{safe}' not found.")
            paths = _doc_paths(safe)
            # Include figures directory if present so committed drafts stay complete.
            if storage.figures_dir.is_dir() and any(storage.figures_dir.iterdir()):
                paths.append("figures")
            return git.commit_paths(paths, payload.message)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/files/{filename}/revert", response_model=Document)
    def revert_file(filename: str, payload: RevertRequest) -> Document:
        try:
            safe = normalize_md_filename(filename)
            git.revert_paths_to_commit(payload.commit_hash, _doc_paths(safe))
            blocks, meta = storage.load_document_with_metadata(safe)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except GitError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Document(
            filename=safe,
            blocks=blocks,
            metadata=meta,
            references_bib=storage.load_references(safe),
            dirty=git.is_file_dirty(_doc_paths(safe)),
            head_commit=git.head_commit(),
        )

    @app.get("/api/files/{filename}/diff", response_model=DocumentDiffResponse)
    def get_diff(
        filename: str, baseline: str | None = Query(default=None)
    ) -> DocumentDiffResponse:
        try:
            safe = normalize_md_filename(filename)
            working_blocks = storage.load_document(safe)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        paths = _doc_paths(safe)
        history = git.log(paths=paths)
        chosen_commit: CommitInfo | None = None
        if baseline:
            for item in history:
                if item.hash.startswith(baseline) or item.short_hash == baseline:
                    chosen_commit = item
                    break
            target_ref = chosen_commit.hash if chosen_commit else baseline
        elif history:
            chosen_commit = history[0]
            target_ref = chosen_commit.hash
        else:
            target_ref = None

        baseline_blocks: list[Block] = []
        if target_ref:
            base_md = git.show_file(target_ref, safe)
            base_mf = git.show_file(target_ref, storage.relative_manifest_path(safe))
            if base_md is not None:
                baseline_blocks = storage.parse_markdown_with_manifest(base_md, base_mf)

        block_diffs, summary = diff_documents(baseline_blocks, working_blocks)
        return DocumentDiffResponse(
            filename=safe,
            baseline_commit=chosen_commit.short_hash if chosen_commit else target_ref,
            baseline_message=chosen_commit.message if chosen_commit else None,
            blocks=block_diffs,
            summary=summary,
        )

    @app.post("/api/figures", response_model=FigureUploadResponse, status_code=201)
    async def upload_figure(file: UploadFile = File(...)) -> FigureUploadResponse:
        data = await _read_upload_bounded(file, MAX_FIGURE_BYTES, "figure")
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded figure is empty.")
        try:
            saved_name, rel_path = storage.save_figure(file.filename or "fig.png", data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        caption = Path(saved_name).stem.replace("_", " ").replace("-", " ").title()
        return FigureUploadResponse(
            filename=saved_name,
            relative_path=rel_path,
            markdown_snippet=f"![{caption}]({rel_path})",
        )

    @app.get("/api/templates", response_model=list[TemplateEntry])
    def list_templates() -> list[TemplateEntry]:
        return [TemplateEntry(**t) for t in template_registry.list_templates()]

    @app.post("/api/templates", response_model=TemplateUploadResponse, status_code=201)
    async def upload_template(
        file: UploadFile = File(...),
        name: str | None = Form(default=None),
        type: str | None = Form(default=None),
        options: str = Form(default=""),
        preamble: str = Form(default=""),
    ) -> TemplateUploadResponse:
        data = await _read_upload_bounded(file, MAX_TEMPLATE_BYTES, "template")
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded template is empty.")
        try:
            entry = template_registry.save_template(
                file.filename or "",
                data,
                name=name,
                template_type=type,
                options=options,
                preamble=preamble,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return TemplateUploadResponse(
            filename=entry["filename"],
            relative_path=entry["relative_path"],
            name=entry["name"],
            type=entry["type"],
            options=entry["options"],
            preamble=entry["preamble"],
            stem=entry["stem"],
            extension=entry["extension"],
        )

    @app.put("/api/templates/{filename}", response_model=TemplateEntry)
    def update_template(filename: str, payload: TemplateUpdateRequest) -> TemplateEntry:
        try:
            entry = template_registry.update_template(
                filename,
                name=payload.name,
                template_type=payload.type,
                options=payload.options,
                preamble=payload.preamble,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        # Keep active Settings consistent if a template's type was switched.
        cur = _current_settings()
        changed = False
        new_preset = cur.latex_preset
        new_bib = cur.bib_style
        if cur.latex_preset == entry["filename"] and entry["type"] != "main":
            new_preset = "article"
            changed = True
        if cur.bib_style == entry["filename"] and entry["type"] != "bib":
            new_bib = "builtin"
            changed = True
        if changed:
            settings_store.save(
                cur.model_copy(
                    update={"latex_preset": new_preset, "bib_style": new_bib}
                )
            )
        return TemplateEntry(**entry)

    @app.delete("/api/templates/{filename}")
    def delete_template(filename: str) -> dict[str, str]:
        try:
            template_registry.delete_template(filename)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        # Auto-reset Settings if the deleted template was active.
        cur = _current_settings()
        changed = False
        new_preset = cur.latex_preset
        new_bib = cur.bib_style
        if cur.latex_preset == filename:
            new_preset = "article"
            changed = True
        if cur.bib_style == filename:
            new_bib = "builtin"
            changed = True
        if changed:
            settings_store.save(
                cur.model_copy(
                    update={"latex_preset": new_preset, "bib_style": new_bib}
                )
            )
        return {"deleted": filename}

    @app.post("/api/files/{filename}/export/latex", response_model=ExportLatexResponse)
    def export_latex(filename: str, payload: ExportLatexRequest) -> ExportLatexResponse:
        try:
            safe = normalize_md_filename(filename)
            disk_blocks, meta = storage.load_document_with_metadata(safe)
            blocks = payload.blocks if payload.blocks is not None else disk_blocks
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        cur = _current_settings()
        doc_title = (
            payload.title
            or meta.title.strip()
            or Path(safe).stem.replace("_", " ").title()
        )
        doc_author = (
            payload.author or meta.author.strip() or cur.default_author or "Author"
        )
        doc_email = payload.email if payload.email is not None else meta.email
        doc_date = payload.date if payload.date is not None else meta.date
        doc_authors = payload.authors if payload.authors is not None else meta.authors
        doc_refs = (
            payload.references_bib
            if payload.references_bib is not None
            else storage.load_references(safe)
        )
        main_tpl, bib_tpl = _resolve_active_templates(cur)
        tex_source = blocks_to_latex(
            blocks,
            title=doc_title,
            author=doc_author,
            email=doc_email,
            date=doc_date,
            authors=doc_authors,
            references_bib=doc_refs,
            preset=cur.latex_preset,
            workspace_dir=ws,
            main_template=main_tpl,
            bib_template=bib_tpl,
        )
        return ExportLatexResponse(
            filename=f"{Path(safe).stem}.tex",
            tex_source=tex_source,
        )

    @app.post("/api/files/{filename}/export/pdf")
    def export_pdf(filename: str, payload: ExportLatexRequest) -> Response:
        try:
            safe = normalize_md_filename(filename)
            disk_blocks, meta = storage.load_document_with_metadata(safe)
            blocks = payload.blocks if payload.blocks is not None else disk_blocks
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        cur = _current_settings()
        doc_title = (
            payload.title
            or meta.title.strip()
            or Path(safe).stem.replace("_", " ").title()
        )
        doc_author = (
            payload.author or meta.author.strip() or cur.default_author or "Author"
        )
        doc_email = payload.email if payload.email is not None else meta.email
        doc_date = payload.date if payload.date is not None else meta.date
        doc_authors = payload.authors if payload.authors is not None else meta.authors
        doc_refs = (
            payload.references_bib
            if payload.references_bib is not None
            else storage.load_references(safe)
        )
        main_tpl, bib_tpl = _resolve_active_templates(cur)
        use_bibtex = bool(bib_tpl and doc_refs.strip())
        tex_source = blocks_to_latex(
            blocks,
            title=doc_title,
            author=doc_author,
            email=doc_email,
            date=doc_date,
            authors=doc_authors,
            references_bib=doc_refs,
            preset=cur.latex_preset,
            workspace_dir=ws,
            main_template=main_tpl,
            bib_template=bib_tpl,
        )
        try:
            pdf_bytes = compile_latex_to_pdf(
                tex_source,
                ws,
                pdflatex_override=cur.pdflatex_path,
                global_templates_dir=template_registry.templates_dir,
                references_bib=doc_refs,
                use_bibtex=use_bibtex,
            )
        except LatexCompileError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        pdf_name = f"{Path(safe).stem}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{pdf_name}"'},
        )

    @app.post("/api/tables/parse")
    async def parse_uploaded_table(
        file: UploadFile = File(...),
        delimiter: str | None = Query(default=None),
        sheet: str | None = Query(default=None),
    ) -> dict:
        data = await _read_upload_bounded(file, MAX_TABLE_BYTES, "table")
        try:
            return parse_table_bytes(
                data,
                filename=file.filename or "table.csv",
                delimiter=delimiter,
                sheet=sheet,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Serve imported figures from workspace/figures/ at /figures/...
    app.mount(
        "/figures",
        StaticFiles(directory=str(storage.figures_dir), check_dir=False),
        name="figures",
    )

    # Serve frontend static files offline.
    if FRONTEND_DIR.is_dir():
        app.mount(
            "/static",
            StaticFiles(directory=str(FRONTEND_DIR)),
            name="static",
        )

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "index.html")

    return app


app = create_app()
