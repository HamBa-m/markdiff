"""Pydantic data models for MarkDiff documents, diffs, and Git history."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

DiffKind = Literal["legacy", "add", "delete", "edit"]


class Block(BaseModel):
    """A single Jupyter-style Markdown block with a core-idea title."""

    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(default="Untitled Block")
    content: str = Field(default="")


class AuthorEntry(BaseModel):
    """Single paper author with optional multiple affiliations and emails."""

    name: str = Field(default="")
    affiliations: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    """Persistent paper metadata stored in the sidecar JSON manifest."""

    title: str = Field(default="")
    author: str = Field(default="")
    email: str = Field(default="")
    date: str = Field(default="")
    authors: list[AuthorEntry] = Field(default_factory=list)


class Document(BaseModel):
    """Full paper draft composed of ordered blocks."""

    filename: str
    blocks: list[Block] = Field(default_factory=list)
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    references_bib: str = Field(default="")
    dirty: bool = False
    head_commit: Optional[str] = None
    project_id: Optional[str] = None
    branch: Optional[str] = None


class ProjectInfo(BaseModel):
    """Summary metadata for a single project-per-folder draft Git repository."""

    id: str
    filename: str
    branch: Optional[str] = None
    dirty: bool = False
    head_commit: Optional[str] = None
    last_commit_message: Optional[str] = None
    last_commit_date: Optional[str] = None


class CreateProjectRequest(BaseModel):
    """Payload for creating a new isolated draft Git repository."""

    name: str = Field(..., min_length=1, max_length=80)
    title: str = Field(default="Abstract")
    initial_content: str = Field(default="")


class CreateDocumentRequest(BaseModel):
    """Payload for creating a new Markdown draft."""

    filename: str = Field(..., min_length=1)
    title: str = Field(default="Introduction")
    initial_content: str = Field(default="")


class SaveDocumentRequest(BaseModel):
    """Payload for saving blocks to disk (or saving under a new filename)."""

    blocks: list[Block]
    metadata: Optional[DocumentMetadata] = None
    references_bib: Optional[str] = None
    new_filename: Optional[str] = None


class CommitRequest(BaseModel):
    """Payload for creating a Git commit snapshot."""

    message: str = Field(..., min_length=1, max_length=200)
    blocks: Optional[list[Block]] = None
    metadata: Optional[DocumentMetadata] = None
    references_bib: Optional[str] = None


class CommitInfo(BaseModel):
    """Summary metadata for a single Git commit."""

    hash: str
    short_hash: str
    author: str
    date: str
    message: str


class RevertRequest(BaseModel):
    """Payload for reverting a document to a previous Git commit."""

    commit_hash: str = Field(..., min_length=4, max_length=64)


class DiffSpan(BaseModel):
    """Atomic diff segment used by the visual renderer."""

    kind: DiffKind
    text: str
    old_text: Optional[str] = None
    is_math: bool = False
    is_code: bool = False


class BlockDiff(BaseModel):
    """Diff representation for a single block comparing baseline vs working."""

    id: str
    status: DiffKind
    title: str
    old_title: Optional[str] = None
    title_changed: bool = False
    content: str
    old_content: Optional[str] = None
    spans: list[DiffSpan] = Field(default_factory=list)


class DocumentDiffResponse(BaseModel):
    """Full diff response for rendering in Panel B."""

    filename: str
    baseline_commit: Optional[str] = None
    baseline_message: Optional[str] = None
    blocks: list[BlockDiff]
    summary: dict[str, int]


class ExportLatexRequest(BaseModel):
    """Options for converting the current draft to a LaTeX script."""

    title: Optional[str] = None
    author: Optional[str] = None
    email: Optional[str] = None
    date: Optional[str] = None
    authors: Optional[list[AuthorEntry]] = None
    references_bib: Optional[str] = None
    blocks: Optional[list[Block]] = None


class ExportLatexResponse(BaseModel):
    """Generated LaTeX script and suggested filename."""

    filename: str
    tex_source: str


class FigureUploadResponse(BaseModel):
    """Response after importing a figure into the local figures/ folder."""

    filename: str
    relative_path: str
    markdown_snippet: str


class TemplateEntry(BaseModel):
    """Metadata for a globally registered LaTeX template file."""

    filename: str
    stem: str
    extension: str
    name: str
    type: str = Field(description="main (.cls/.sty) or bib (.bst)")
    options: str = Field(default="")
    preamble: str = Field(default="")
    size_bytes: int = Field(default=0)
    relative_path: str


class TemplateUploadResponse(BaseModel):
    """Response after uploading a LaTeX template file into templates/."""

    filename: str
    relative_path: str
    name: str = ""
    type: str = "main"
    options: str = ""
    preamble: str = ""
    stem: str = ""
    extension: str = ""


class TemplateUpdateRequest(BaseModel):
    """Request body for editing a registered global template's metadata."""

    name: Optional[str] = Field(default=None, max_length=120)
    type: Optional[str] = Field(default=None, max_length=16)
    options: Optional[str] = Field(default=None, max_length=200)
    preamble: Optional[str] = Field(default=None, max_length=8000)


class RenameProjectRequest(BaseModel):
    """Request body for renaming an existing project repository."""

    name: str = Field(min_length=1, max_length=120)


class AppSettings(BaseModel):
    """Persisted local preferences configurable from the Settings modal."""

    workspace_dir: str = Field(default="")
    default_author: str = Field(default="Author", max_length=120)
    git_author_name: str = Field(default="", max_length=120)
    git_author_email: str = Field(default="", max_length=160)
    pdflatex_path: str = Field(default="", max_length=400)
    latex_preset: str = Field(default="article", max_length=160)
    bib_style: str = Field(default="builtin", max_length=160)
    log_level: str = Field(default="INFO", max_length=16)
    autosave_delay_ms: int = Field(default=350, ge=100, le=5000)
    spellcheck: bool = Field(default=False)


class LatexPresetInfo(BaseModel):
    """Metadata for a single selectable LaTeX/PDF output preset."""

    id: str
    label: str
    description: str


class SettingsResponse(BaseModel):
    """API response bundling settings with runtime environment diagnostics."""

    settings: AppSettings
    effective_workspace: str
    detected_pdflatex: Optional[str] = None
    latex_presets: list[LatexPresetInfo] = Field(default_factory=list)
    templates: list[TemplateEntry] = Field(default_factory=list)
    restart_required: bool = False


class LogsResponse(BaseModel):
    """Response for the in-app log viewer (`GET /api/logs`)."""

    log_file: str
    level: str
    lines: list[str] = Field(default_factory=list)
