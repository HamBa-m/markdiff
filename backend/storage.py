"""Filesystem storage for plain Markdown files, sidecar JSON manifests, and figures.

Design decision (2B):
- Every paper `<name>.md` contains pure, untouched Markdown with no injected markers.
- Block titles and IDs live in `.markdiff/<name>.json` alongside the workspace.
- Figures are stored as separate files under `figures/` and referenced relatively.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from backend.models import Block, DocumentMetadata

MANIFEST_DIRNAME = ".markdiff"
FIGURES_DIRNAME = "figures"
TEMPLATES_DIRNAME = "templates"
REFERENCES_FILENAME = "references.bib"
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
ALLOWED_FIGURE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".pdf",
}
ALLOWED_TEMPLATE_EXTENSIONS = {
    ".sty",
    ".cls",
    ".bst",
    ".def",
    ".clo",
    ".bbx",
    ".cbx",
}
BLOCK_SEPARATOR = "\n\n"


def normalize_md_filename(filename: str) -> str:
    """Validate and normalize a Markdown filename, preventing path traversal."""
    cleaned = filename.strip().replace("\\", "/")
    if "/" in cleaned or cleaned.startswith("."):
        raise ValueError(f"Invalid filename '{filename}': must be a plain filename.")
    if not cleaned.lower().endswith(".md"):
        cleaned = f"{cleaned}.md"
    if not SAFE_NAME_RE.match(cleaned):
        raise ValueError(
            f"Invalid filename '{filename}': use letters, numbers, '.', '_', or '-'."
        )
    return cleaned


def sanitize_figure_filename(filename: str) -> str:
    """Return a safe filename for an uploaded figure."""
    base = Path(filename.replace("\\", "/")).name
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(base).stem).strip("._-")
    suffix = Path(base).suffix.lower()
    if suffix not in ALLOWED_FIGURE_EXTENSIONS:
        raise ValueError(
            f"Unsupported figure extension '{suffix}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_FIGURE_EXTENSIONS))}"
        )
    if not stem:
        stem = f"fig_{uuid.uuid4().hex[:8]}"
    return f"{stem}{suffix}"


def sanitize_template_filename(filename: str) -> str:
    """Validate and return a safe filename for an uploaded LaTeX template file."""
    cleaned = filename.strip().replace("\\", "/")
    if "/" in cleaned or cleaned.startswith("."):
        raise ValueError(
            f"Invalid template filename '{filename}': must be a plain filename."
        )
    suffix = Path(cleaned).suffix.lower()
    if suffix not in ALLOWED_TEMPLATE_EXTENSIONS:
        raise ValueError(
            f"Unsupported template extension '{suffix}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_TEMPLATE_EXTENSIONS))}"
        )
    if not SAFE_NAME_RE.match(cleaned):
        raise ValueError(
            f"Invalid template filename '{filename}': "
            "use letters, numbers, '.', '_', or '-'."
        )
    return cleaned


def _new_block_id() -> str:
    return uuid.uuid4().hex[:8]


class PaperStorage:
    """Manages plain `.md` files, sidecar manifests, and `figures/` in a workspace."""

    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir.resolve()
        self.manifest_dir = self.workspace_dir / MANIFEST_DIRNAME
        self.figures_dir = self.workspace_dir / FIGURES_DIRNAME
        self.templates_dir = self.workspace_dir / TEMPLATES_DIRNAME
        self.ensure_dirs()

    def ensure_dirs(self) -> None:
        """Create workspace, manifest, figures, and templates directories if missing."""
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

    def md_path(self, filename: str) -> Path:
        """Return the resolved path to a `.md` file inside the workspace."""
        safe = normalize_md_filename(filename)
        path = (self.workspace_dir / safe).resolve()
        if path.parent != self.workspace_dir:
            raise ValueError(f"Path escape detected for '{filename}'.")
        return path

    def manifest_path(self, filename: str) -> Path:
        """Return the resolved path to the sidecar JSON manifest for a `.md` file."""
        safe = normalize_md_filename(filename)
        stem = Path(safe).stem
        path = (self.manifest_dir / f"{stem}.json").resolve()
        if path.parent != self.manifest_dir:
            raise ValueError(f"Path escape detected for manifest '{filename}'.")
        return path

    def relative_manifest_path(self, filename: str) -> str:
        """Return workspace-relative POSIX path to the sidecar manifest."""
        safe = normalize_md_filename(filename)
        return f"{MANIFEST_DIRNAME}/{Path(safe).stem}.json"

    def list_documents(self) -> list[str]:
        """List all `.md` files in the workspace sorted alphabetically."""
        self.ensure_dirs()
        return sorted(
            p.name
            for p in self.workspace_dir.iterdir()
            if p.is_file() and p.suffix.lower() == ".md"
        )

    def exists(self, filename: str) -> bool:
        """Check whether a `.md` file exists in the workspace."""
        return self.md_path(filename).is_file()

    def parse_markdown_with_manifest(
        self, md_text: str, manifest_raw: str | None
    ) -> list[Block]:
        """Reconstruct `Block[]` from plain Markdown and optional sidecar JSON.

        When the manifest is missing or out of sync (e.g. external edits to the `.md`),
        this gracefully preserves all Markdown text without dropping any lines.
        """
        if not manifest_raw:
            return [
                Block(
                    id=_new_block_id(),
                    title="Full Draft",
                    content=md_text,
                )
            ]

        try:
            data: dict[str, Any] = json.loads(manifest_raw)
        except json.JSONDecodeError:
            return [
                Block(
                    id=_new_block_id(),
                    title="Full Draft",
                    content=md_text,
                )
            ]

        entries = data.get("blocks", [])
        if not isinstance(entries, list) or not entries:
            return [
                Block(
                    id=_new_block_id(),
                    title="Full Draft",
                    content=md_text,
                )
            ]

        # Preferred exact character-offset slicing when lengths match.
        reconstructed = self._slice_by_char_lengths(md_text, entries)
        if reconstructed is not None:
            return reconstructed

        # Fallback: line-count slicing if the user tweaked whitespace externally.
        return self._slice_by_line_counts(md_text, entries)

    def _slice_by_char_lengths(
        self, md_text: str, entries: list[dict[str, Any]]
    ) -> list[Block] | None:
        if not all(isinstance(e.get("char_length"), int) for e in entries):
            return None
        sep_len = len(BLOCK_SEPARATOR)
        expected = sum(int(e["char_length"]) for e in entries) + sep_len * (
            len(entries) - 1
        )
        if expected != len(md_text):
            return None

        blocks: list[Block] = []
        cursor = 0
        for idx, entry in enumerate(entries):
            length = int(entry["char_length"])
            content = md_text[cursor : cursor + length]
            cursor += length
            if idx < len(entries) - 1:
                if md_text[cursor : cursor + sep_len] != BLOCK_SEPARATOR:
                    return None
                cursor += sep_len
            blocks.append(
                Block(
                    id=str(entry.get("id") or _new_block_id()),
                    title=str(entry.get("title") or f"Block {idx + 1}"),
                    content=content,
                )
            )
        return blocks

    def _slice_by_line_counts(
        self, md_text: str, entries: list[dict[str, Any]]
    ) -> list[Block]:
        lines = md_text.splitlines()
        cursor = 0
        blocks: list[Block] = []
        for idx, entry in enumerate(entries):
            count = int(entry.get("line_count", 0))
            if idx == len(entries) - 1:
                chunk = lines[cursor:]
            else:
                chunk = lines[cursor : cursor + max(count, 0)]
                cursor += max(count, 0)
                # Skip a single blank separator line inserted between blocks.
                if cursor < len(lines) and lines[cursor] == "":
                    cursor += 1
            blocks.append(
                Block(
                    id=str(entry.get("id") or _new_block_id()),
                    title=str(entry.get("title") or f"Block {idx + 1}"),
                    content="\n".join(chunk),
                )
            )
        return blocks

    def serialize_blocks(
        self,
        filename: str,
        blocks: list[Block],
        metadata: DocumentMetadata | None = None,
    ) -> tuple[str, str]:
        """Serialize ordered blocks into `(plain_markdown, manifest_json)`."""
        safe = normalize_md_filename(filename)
        md_text = BLOCK_SEPARATOR.join(block.content for block in blocks)
        meta = metadata or DocumentMetadata()
        manifest = {
            "version": 1,
            "file": safe,
            "separator": BLOCK_SEPARATOR,
            "metadata": meta.model_dump(),
            "blocks": [
                {
                    "id": block.id,
                    "title": block.title,
                    "char_length": len(block.content),
                    "line_count": len(block.content.splitlines()) or 1,
                }
                for block in blocks
            ],
        }
        manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        return md_text, manifest_json

    def parse_metadata(self, manifest_raw: str | None) -> DocumentMetadata:
        """Extract `DocumentMetadata` from sidecar manifest JSON, if present."""
        if not manifest_raw:
            return DocumentMetadata()
        try:
            data = json.loads(manifest_raw)
        except json.JSONDecodeError:
            return DocumentMetadata()
        raw_meta = data.get("metadata")
        if not isinstance(raw_meta, dict):
            return DocumentMetadata()
        try:
            return DocumentMetadata(**raw_meta)
        except ValueError:
            return DocumentMetadata()

    def load_document_with_metadata(
        self, filename: str
    ) -> tuple[list[Block], DocumentMetadata]:
        """Read a `.md` file, its block list, and sidecar metadata from disk."""
        md_file = self.md_path(filename)
        if not md_file.is_file():
            raise FileNotFoundError(f"Document '{filename}' not found.")
        md_text = md_file.read_text(encoding="utf-8")
        mf_file = self.manifest_path(filename)
        manifest_raw = (
            mf_file.read_text(encoding="utf-8") if mf_file.is_file() else None
        )
        blocks = self.parse_markdown_with_manifest(md_text, manifest_raw)
        metadata = self.parse_metadata(manifest_raw)
        return blocks, metadata

    def load_document(self, filename: str) -> list[Block]:
        """Read a `.md` file and its sidecar manifest from disk."""
        blocks, _ = self.load_document_with_metadata(filename)
        return blocks

    def save_document(
        self,
        filename: str,
        blocks: list[Block],
        metadata: DocumentMetadata | None = None,
    ) -> str:
        """Write plain `.md` and sidecar `.markdiff/<stem>.json` atomically."""
        safe = normalize_md_filename(filename)
        self.ensure_dirs()
        md_text, manifest_json = self.serialize_blocks(safe, blocks, metadata)
        self.md_path(safe).write_text(md_text, encoding="utf-8")
        self.manifest_path(safe).write_text(manifest_json, encoding="utf-8")
        return safe

    def delete_document(self, filename: str) -> None:
        """Delete a `.md` file and its sidecar JSON manifest from disk."""
        md_file = self.md_path(filename)
        if not md_file.is_file():
            raise FileNotFoundError(f"Document '{filename}' not found.")
        md_file.unlink()
        mf_file = self.manifest_path(filename)
        if mf_file.is_file():
            mf_file.unlink()

    def references_path(self) -> Path:
        """Return path to `references.bib` inside this workspace/project directory."""
        return (self.workspace_dir / REFERENCES_FILENAME).resolve()

    def load_references(self, filename: str | None = None) -> str:
        """Load BibTeX references from `references.bib`, falling back to sidecar JSON."""
        bib_file = self.references_path()
        if bib_file.is_file():
            return bib_file.read_text(encoding="utf-8")
        if filename:
            mf_file = self.manifest_path(filename)
            if mf_file.is_file():
                try:
                    data = json.loads(mf_file.read_text(encoding="utf-8"))
                    val = data.get("references_bib")
                    if isinstance(val, str):
                        return val
                except (OSError, json.JSONDecodeError):
                    return ""
        return ""

    def save_references(self, bib_text: str) -> str:
        """Write BibTeX references to `references.bib` (keeps `.md` completely clean)."""
        self.ensure_dirs()
        self.references_path().write_text(bib_text or "", encoding="utf-8")
        return REFERENCES_FILENAME

    def save_figure(self, original_filename: str, data: bytes) -> tuple[str, str]:
        """Save an imported figure into `figures/` and return `(filename, rel_path)`."""
        self.ensure_dirs()
        safe = sanitize_figure_filename(original_filename)
        target = self.figures_dir / safe
        if target.exists():
            stem = target.stem
            suffix = target.suffix
            safe = f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"
            target = self.figures_dir / safe
        target.write_bytes(data)
        return safe, f"{FIGURES_DIRNAME}/{safe}"

    def list_templates(self) -> list[str]:
        """List all template files in `templates/` sorted alphabetically."""
        self.ensure_dirs()
        return sorted(
            p.name
            for p in self.templates_dir.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_TEMPLATE_EXTENSIONS
        )

    def save_template(self, original_filename: str, data: bytes) -> tuple[str, str]:
        """Save an uploaded LaTeX template file into `templates/`."""
        self.ensure_dirs()
        safe = sanitize_template_filename(original_filename)
        target = (self.templates_dir / safe).resolve()
        if target.parent != self.templates_dir:
            raise ValueError(
                f"Path escape detected for template '{original_filename}'."
            )
        target.write_bytes(data)
        return safe, f"{TEMPLATES_DIRNAME}/{safe}"

    def delete_template(self, filename: str) -> None:
        """Delete a LaTeX template file from `templates/`."""
        safe = sanitize_template_filename(filename)
        target = (self.templates_dir / safe).resolve()
        if target.parent != self.templates_dir:
            raise ValueError(f"Path escape detected for template '{filename}'.")
        if not target.is_file():
            raise FileNotFoundError(f"Template '{safe}' not found.")
        target.unlink()
